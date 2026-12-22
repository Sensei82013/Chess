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
#include "net.h"
#include "scanner.h"
#include "st25r100.h"

static const char *TAG = "web";

extern const char index_html_start[] asm("_binary_index_html_start");
extern const char index_html_end[] asm("_binary_index_html_end");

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

static esp_err_t get_index(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, index_html_start, index_html_end - index_html_start);
}

static esp_err_t get_state(httpd_req_t *req)
{
    sbuf_t b = {.cap = 12288};
    b.buf = malloc(b.cap);
    if (!b.buf) return httpd_resp_send_500(req);

    char ap[33], home[33], ip[16];
    net_info(ap, sizeof ap, home, sizeof home, ip, sizeof ip);
    const esp_app_desc_t *d = esp_app_get_description();
    sb_printf(&b, "{\"fw\":\"%s %s %s\",\"uptime\":%lld,\"ap\":\"%s\",\"home\":\"%s\",\"ip\":\"%s\",",
              d->version, d->date, d->time, esp_timer_get_time() / 1000000, ap, home, ip);

    app_lock();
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
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.stack_size = 10240;
    cfg.recv_wait_timeout = 15;
    cfg.lru_purge_enable = true;
    httpd_handle_t srv = NULL;
    if (httpd_start(&srv, &cfg) != ESP_OK) {
        ESP_LOGE(TAG, "web server did not start");
        return;
    }
    const httpd_uri_t uris[] = {
        {.uri = "/", .method = HTTP_GET, .handler = get_index},
        {.uri = "/api/state", .method = HTTP_GET, .handler = get_state},
        {.uri = "/api/cmd", .method = HTTP_POST, .handler = post_cmd},
        {.uri = "/api/wifi", .method = HTTP_POST, .handler = post_wifi},
        {.uri = "/api/ota", .method = HTTP_POST, .handler = post_ota},
    };
    for (size_t i = 0; i < sizeof uris / sizeof uris[0]; i++) httpd_register_uri_handler(srv, &uris[i]);

    const esp_timer_create_args_t t = {.callback = mark_good, .name = "ota_ok"};
    esp_timer_handle_t h;
    if (esp_timer_create(&t, &h) == ESP_OK) esp_timer_start_once(h, 20 * 1000000);
    const esp_partition_t *run = esp_ota_get_running_partition();
    printf("web: running from %s, firmware %s\n", run ? run->label : "?", esp_app_get_description()->version);
}
