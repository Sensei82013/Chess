#include "web.h"
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "app.h"
#include "bus.h"
#include "esp_app_desc.h"
#include "esp_console.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "health.h"
#include "net.h"
#include "scanner.h"
#include "st25r100.h"
#include "voice.h"
#include "web/app_version.h"

static const char *TAG = "web";
static char build_id[9];               /* first 8 hex digits of the ELF's SHA-256: new on every build */

extern const char index_html_start[] asm("_binary_index_html_start");
extern const char index_html_end[] asm("_binary_index_html_end");
/* the web app (webapp/build.py writes this gzipped copy of dist/chessboard.html) */
extern const char app_gz_start[] asm("_binary_app_html_gz_start");
extern const char app_gz_end[] asm("_binary_app_html_gz_end");

/* --------------------------------------------------------------- helpers */

typedef struct {
    char *buf;
    size_t len, cap;
} sbuf_t;

static void sb_printf(sbuf_t *b, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
static void sb_printf(sbuf_t *b, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(b->buf + b->len, b->cap - b->len, fmt, ap);
    va_end(ap);
    if (n > 0) b->len += (size_t)n < b->cap - b->len ? (size_t)n : b->cap - b->len - 1;
}

/* Reads the whole body (up to cap-1 bytes) as a string. */
static int read_body(httpd_req_t *req, char *buf, size_t cap)
{
    size_t got = 0;
    while (got < req->content_len && got < cap - 1) {
        int r = httpd_req_recv(req, buf + got, cap - 1 - got);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0) return -1;
        got += r;
    }
    buf[got] = 0;
    return (int)got;
}

static void hex64(sbuf_t *b, const char *key, uint64_t v)
{
    sb_printf(b, "\"%s\":\"%016llx\",", key, (unsigned long long)v);
}

/* ------------------------------------------------------------- handlers */

/* The plain dashboard (kept for bring-up: no setup, just the state). */
static esp_err_t get_dash(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, index_html_start, index_html_end - index_html_start);
}

/* The web app, sent gzipped as built (every browser takes gzip). */
static esp_err_t get_app(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html; charset=utf-8");
    httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
    httpd_resp_set_hdr(req, "Cache-Control", "no-cache");
    return httpd_resp_send(req, app_gz_start, app_gz_end - app_gz_start);
}

/* Unknown paths, such as a phone's "is there internet?" check, go to the app,
 * which makes the phone show its "sign in to network" page with the app in it. */
static esp_err_t to_app(httpd_req_t *req, httpd_err_code_t err)
{
    /* Asked by the board's own name or address: just go home. Asked for some
     * other site (the captive DNS sent it here): go to the access point's address. */
    char host[64] = "";
    httpd_req_get_hdr_value_str(req, "Host", host, sizeof host);
    bool ours = strstr(host, "chessboard") != NULL || strspn(host, "0123456789.:") == strlen(host);
    httpd_resp_set_status(req, "302 Found");
    httpd_resp_set_hdr(req, "Location", ours ? "/" : "http://192.168.4.1/");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, "", 0);
}

static void json_str(sbuf_t *b, const char *s)
{
    sb_printf(b, "\"");
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') sb_printf(b, "\\%c", c);
        else if (c < 0x20) sb_printf(b, "\\u%04x", c);
        else sb_printf(b, "%c", c);
    }
    sb_printf(b, "\"");
}

/* GET /api/wifi/scan -> [{"ssid":"…","rssi":-48,"auth":true}, …], strongest first */
static esp_err_t get_scan(httpd_req_t *req)
{
    enum { MAX = 20 };
    net_ap_t *aps = calloc(MAX, sizeof *aps);
    sbuf_t b = {.cap = 2048};
    b.buf = malloc(b.cap);
    if (!aps || !b.buf) {
        free(aps); free(b.buf);
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "out of memory");
    }
    int n = net_scan(aps, MAX);
    if (n < 0) {
        free(aps); free(b.buf);
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "scan failed, try again");
    }
    b.buf[0] = 0;
    sb_printf(&b, "[");
    for (int i = 0; i < n; i++) {
        sb_printf(&b, "%s{\"ssid\":", i ? "," : "");
        json_str(&b, aps[i].ssid);
        sb_printf(&b, ",\"rssi\":%d,\"auth\":%s}", aps[i].rssi, aps[i].secure ? "true" : "false");
    }
    sb_printf(&b, "]");
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t r = httpd_resp_send(req, b.buf, b.len);
    free(aps); free(b.buf);
    return r;
}

static esp_err_t get_state(httpd_req_t *req)
{
    sbuf_t b = {.cap = 12288};
    char q[24];
    if (httpd_req_get_url_query_str(req, q, sizeof q) == ESP_OK && strstr(q, "app")) voice_app_seen();
    b.buf = malloc(b.cap);
    if (!b.buf) return httpd_resp_send_500(req);

    char ap[33], home[33], ip[16];
    net_info(ap, sizeof ap, home, sizeof home, ip, sizeof ip);
    const esp_app_desc_t *d = esp_app_get_description();
    sb_printf(&b, "{\"fw\":\"%s %s %s\",\"build\":\"%s\",\"app\":\"%s\",\"uptime\":%lld,\"ap\":\"%s\",\"home\":\"%s\",\"ip\":\"%s\",",
              d->version, d->date, d->time, build_id, WEB_APP_VERSION, esp_timer_get_time() / 1000000, ap, home, ip);
    sb_printf(&b, "\"voice\":\"%s\",\"voicePack\":%d,", voice_get(), voice_ready());
    restart_t rs;
    health_log(&rs, 1);
    net_stats_t ns;
    net_stats(&ns);
    sb_printf(&b, "\"start\":%u,\"startWhy\":\"%s\",\"prevUp\":%d,\"wifiJoins\":%u,\"wifiDrops\":%u,\"wifiLost\":\"%s\",",
              (unsigned)rs.boot, health_reason_name(rs.reason), rs.prev_known ? (int)rs.prev_up_s : -1, (unsigned)ns.joins,
              (unsigned)ns.drops, net_reason_name(ns.last_reason));

    app_lock();
    const eq_settings_t *q_eq = &app.eq;
    sb_printf(&b, "\"volume\":%u,\"eq\":[%u,%d,%d,%d,%d,%d,%u],\"eqOn\":%d,",
              app.settings.volume, q_eq->hp_hz, q_eq->gain[0], q_eq->gain[1], q_eq->gain[2], q_eq->gain[3],
              q_eq->gain[4], q_eq->lp_hz, voice_shapeable());
    sb_printf(&b, "\"tiles\":[");
    for (int t = 0; t < TILE_COUNT; t++)
        sb_printf(&b, "%s{\"name\":\"%s\",\"present\":%d,\"ma\":%d}", t ? "," : "", TILE_MAP[t].name,
                  !!(bus_present() & (1 << t)), app.led_ma[t]);
    board_view_t v;
    game_view(&app.game, &v);
    char fen[96];
    chess_to_fen(&app.game.pos, fen, sizeof fen);
    sb_printf(&b, "],\"readers\":%d,\"scan\":%d,\"rounds\":%u,\"buserr\":%u,\"pieces\":%u,"
                  "\"phase\":%d,\"status\":%d,\"fen\":\"%s\",\"lifted\":%d,\"check\":%d,"
                  "\"last\":[%d,%d],\"hint\":[%d,%d],",
              scanner_working_readers(), app.scanning, (unsigned)app.rounds, (unsigned)bus_error_count(),
              app.pieces.count, v.phase, v.status, fen, v.lifted, v.check_square, v.last_from, v.last_to,
              v.hint_from, v.hint_to);
    hex64(&b, "targets", v.targets);
    hex64(&b, "captures", v.captures);
    hex64(&b, "danger", v.danger);
    hex64(&b, "wrong", v.wrong);
    hex64(&b, "missing", v.missing);
    uint8_t board[SQUARE_COUNT];
    tracker_board(&app.tracker, &app.pieces, board);
    sb_printf(&b, "\"sq\":[");
    for (int s = 0; s < SQUARE_COUNT; s++) {
        const reader_t *r = &readers[s];
        sb_printf(&b, "%s{\"p\":\"%c\",\"ok\":%d,\"id\":%u,\"polls\":%u,\"tags\":%u,\"err\":%u,\"uid\":\"",
                  s ? "," : "", chess_piece_char(board[s]), r->ok, r->id, (unsigned)r->polls,
                  (unsigned)r->tags, (unsigned)r->errors);
        for (int i = 0; i < app.tracker.sq[s].uid.len; i++) sb_printf(&b, "%02X", app.tracker.sq[s].uid.b[i]);
        sb_printf(&b, "\"}");
    }
    app_unlock();
    sb_printf(&b, "]}");

    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    esp_err_t e = httpd_resp_send(req, b.buf, b.len);
    free(b.buf);
    return e;
}

/* Runs a console command here, catching what it prints: stdout is per task. */
static esp_err_t post_cmd(httpd_req_t *req)
{
    char line[256];
    if (read_body(req, line, sizeof line) < 0) return httpd_resp_send_500(req);
    line[strcspn(line, "\r\n")] = 0;
    const size_t cap = 16384;
    char *out = calloc(1, cap);
    if (!out) return httpd_resp_send_500(req);
    FILE *f = fmemopen(out, cap - 1, "w");
    if (!f) { free(out); return httpd_resp_send_500(req); }
    FILE *old = stdout;
    stdout = f;
    int ret = 0;
    esp_err_t err = esp_console_run(line, &ret);
    fflush(f);
    stdout = old;
    long n = ftell(f);
    fclose(f);
    if (n < 0) n = 0;
    if (n >= (long)cap) n = cap - 1;
    out[n] = 0;
    if (err == ESP_ERR_NOT_FOUND) snprintf(out, cap, "unknown command '%s' (try help)\n", line);
    httpd_resp_set_type(req, "text/plain");
    esp_err_t e = httpd_resp_send(req, out, strlen(out));
    free(out);
    return e;
}

static esp_err_t post_wifi(httpd_req_t *req)
{
    char body[128];
    if (read_body(req, body, sizeof body) < 0) return httpd_resp_send_500(req);
    char *nl = strchr(body, '\n');
    const char *pass = "";
    if (nl) { *nl = 0; pass = nl + 1; }
    body[strcspn(body, "\r")] = 0;
    net_set_home(body, pass);
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_sendstr(req, body[0] ? "joining; the board's address on it shows up here once it has one\n"
                                           : "home network forgotten\n");
}

/* Says a line on the board's speaker. Body: the voice id, a newline, the text.
 * Answers {"said":true} or {"said":false} (the app then speaks it itself). */
static esp_err_t post_say(httpd_req_t *req)
{
    char *body = malloc(1600);
    if (!body) return httpd_resp_send_500(req);
    if (read_body(req, body, 1600) < 0) { free(body); return httpd_resp_send_500(req); }
    char *text = strchr(body, '\n');
    const char *id = "";
    if (text) { *text++ = 0; id = body; } else text = body;
    bool said = voice_say(id, text);
    free(body);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_sendstr(req, said ? "{\"said\":true}" : "{\"said\":false}");
}

/* A new voice pack (tools/voice/make_voice_pack.py) into the "storage" partition */
static esp_err_t post_voice(httpd_req_t *req)
{
    if (!voice_write_begin(req->content_len)) {
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "no room for that pack\n");
        return ESP_FAIL;
    }
    printf("voice: receiving a %u byte pack\n", (unsigned)req->content_len);
    char *buf = malloc(4096);
    bool ok = buf != NULL;
    size_t got = 0;
    while (ok && got < req->content_len) {
        int r = httpd_req_recv(req, buf, 4096);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0 || !voice_write(buf, (size_t)r)) ok = false;
        else got += (size_t)r;
    }
    free(buf);
    ok = voice_write_end() && ok;
    char info[200];
    voice_info(info, sizeof info);
    printf("voice: %s\n", ok ? info : "the upload failed");
    httpd_resp_set_type(req, "text/plain");
    if (!ok) { httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "the voice pack did not load\n"); return ESP_FAIL; }
    strncat(info, "\n", sizeof info - strlen(info) - 1);
    return httpd_resp_sendstr(req, info);
}

static void reboot_later(void *arg)
{
    vTaskDelay(pdMS_TO_TICKS(500));
    esp_restart();
}

static esp_err_t post_ota(httpd_req_t *req)
{
    const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
    if (!part || req->content_len == 0 || req->content_len > part->size) {
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "no image, or it does not fit");
        return ESP_FAIL;
    }
    esp_ota_handle_t ota;
    esp_err_t err = esp_ota_begin(part, OTA_WITH_SEQUENTIAL_WRITES, &ota);
    if (err != ESP_OK) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, esp_err_to_name(err));
        return ESP_FAIL;
    }
    printf("ota: receiving %u bytes into %s\n", (unsigned)req->content_len, part->label);
    char *buf = malloc(4096);
    size_t got = 0;
    while (buf && got < req->content_len) {
        int r = httpd_req_recv(req, buf, 4096);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0) { err = ESP_FAIL; break; }
        err = esp_ota_write(ota, buf, r);
        if (err != ESP_OK) break;
        got += r;
    }
    free(buf);
    if (!buf) err = ESP_ERR_NO_MEM;
    if (err == ESP_OK) err = esp_ota_end(ota);      /* checks the image */
    else esp_ota_abort(ota);
    if (err == ESP_OK) err = esp_ota_set_boot_partition(part);
    if (err != ESP_OK) {
        printf("ota: failed: %s\n", esp_err_to_name(err));
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, esp_err_to_name(err));
        return ESP_FAIL;
    }
    printf("ota: ok, restarting into %s\n", part->label);
    httpd_resp_sendstr(req, "ok, restarting\n");
    xTaskCreate(reboot_later, "reboot", 2048, NULL, 5, NULL);
    return ESP_OK;
}

/* ----------------------------------------------------------------- start */

static void mark_good(void *arg)
{
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK &&
        st == ESP_OTA_IMG_PENDING_VERIFY) {
        esp_ota_mark_app_valid_cancel_rollback();
        printf("ota: new firmware stayed up, kept\n");
    }
}

void web_start(void)
{
    esp_app_get_elf_sha256(build_id, sizeof build_id);
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.stack_size = 10240;
    cfg.recv_wait_timeout = 15;
    cfg.lru_purge_enable = true;
    cfg.max_uri_handlers = 14;
    httpd_handle_t srv = NULL;
    if (httpd_start(&srv, &cfg) != ESP_OK) {
        ESP_LOGE(TAG, "web server did not start");
        return;
    }
    const httpd_uri_t uris[] = {
        {.uri = "/", .method = HTTP_GET, .handler = get_app},
        {.uri = "/dash", .method = HTTP_GET, .handler = get_dash},
        {.uri = "/api/state", .method = HTTP_GET, .handler = get_state},
        {.uri = "/api/wifi/scan", .method = HTTP_GET, .handler = get_scan},
        {.uri = "/api/cmd", .method = HTTP_POST, .handler = post_cmd},
        {.uri = "/api/wifi", .method = HTTP_POST, .handler = post_wifi},
        {.uri = "/api/ota", .method = HTTP_POST, .handler = post_ota},
        {.uri = "/api/say", .method = HTTP_POST, .handler = post_say},
        {.uri = "/api/voice", .method = HTTP_POST, .handler = post_voice},
    };
    for (size_t i = 0; i < sizeof uris / sizeof uris[0]; i++) httpd_register_uri_handler(srv, &uris[i]);
    httpd_register_err_handler(srv, HTTPD_404_NOT_FOUND, to_app);

    const esp_timer_create_args_t t = {.callback = mark_good, .name = "ota_ok"};
    esp_timer_handle_t h;
    if (esp_timer_create(&t, &h) == ESP_OK) esp_timer_start_once(h, 20 * 1000000);
    const esp_partition_t *run = esp_ota_get_running_partition();
    printf("web: running from %s, firmware %s\n", run ? run->label : "?", esp_app_get_description()->version);
}
