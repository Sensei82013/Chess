#include "net.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "mdns.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"

static const char *TAG = "net";
static const char *NS = "wifi";

static esp_netif_t *sta_if;
static char ap_ssid[24];
static char home_ssid[33];
static char home_ip[16];
static bool have_home;
static volatile bool scanning;      /* hold the reconnect loop while a scan runs */

static esp_timer_handle_t retry_timer;
static net_stats_t stats;

static uint32_t now_s(void) { return (uint32_t)(esp_timer_get_time() / 1000000); }

const char *net_reason_name(uint8_t r)
{
    static char other[32];
    switch (r) {
    case 0:                                  return "-";
    case WIFI_REASON_BEACON_TIMEOUT:         return "it stopped answering";
    case WIFI_REASON_NO_AP_FOUND:
    case WIFI_REASON_NO_AP_FOUND_W_COMPATIBLE_SECURITY:
    case WIFI_REASON_NO_AP_FOUND_IN_AUTHMODE_THRESHOLD:
    case WIFI_REASON_NO_AP_FOUND_IN_RSSI_THRESHOLD:
                                             return "not found";
    case WIFI_REASON_AUTH_FAIL:
    case WIFI_REASON_HANDSHAKE_TIMEOUT:
    case WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT: return "password refused, or a weak signal";
    case WIFI_REASON_CONNECTION_FAIL:
    case WIFI_REASON_ASSOC_FAIL:             return "the router turned it away";
    default:
        snprintf(other, sizeof other, "the router let it go (code %u)", r);
        return other;
    }
}

static void retry(void *arg)
{
    if (have_home && !scanning && !home_ip[0]) esp_wifi_connect();
}

/* Each try scans every channel, and the board's own network shares the radio,
 * so CHESSBOARD stops answering while a try runs. When the home network is gone
 * for a while (Tile 1, 2026-12-24: the router restarted and was away for two
 * minutes, and a laptop on CHESSBOARD kept getting dropped), wait longer between
 * tries so the board's own network stays usable meanwhile. */
static void retry_later(void)
{
    static const uint8_t DELAY_S[] = {0, 1, 2, 5, 10, 20, 30};
    const unsigned last = sizeof DELAY_S / sizeof *DELAY_S - 1;
    uint8_t d = DELAY_S[stats.tries < last ? stats.tries : last];
    stats.tries++;
    esp_timer_stop(retry_timer);
    if (!d) esp_wifi_connect();
    else esp_timer_start_once(retry_timer, d * 1000000ULL);
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START && have_home) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        const wifi_event_sta_disconnected_t *e = data;
        if (home_ip[0]) {                       /* was on it: a drop */
            stats.drops++;
            stats.last_reason = e->reason;
            stats.lost_at_s = now_s();
            stats.tries = 0;
            printf("wifi: lost %s (%s), trying again\n", home_ssid, net_reason_name(e->reason));
        }
        home_ip[0] = 0;
        if (have_home && !scanning) retry_later();   /* keep trying; the AP stays up meanwhile */
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        const ip_event_got_ip_t *e = data;
        snprintf(home_ip, sizeof home_ip, IPSTR, IP2STR(&e->ip_info.ip));
        stats.joins++;
        stats.joined_at_s = now_s();
        printf("wifi: joined %s after %u tries, the app at http://%s/\n", home_ssid,
               (unsigned)stats.tries, home_ip);
        stats.tries = 0;
    }
}

void net_stats(net_stats_t *out)
{
    *out = stats;
}

static void load_home(char *ssid, char *pass)
{
    ssid[0] = pass[0] = 0;
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READONLY, &h) != ESP_OK) return;
    size_t n = 33;
    if (nvs_get_str(h, "ssid", ssid, &n) != ESP_OK) ssid[0] = 0;
    n = 65;
    if (nvs_get_str(h, "pass", pass, &n) != ESP_OK) pass[0] = 0;
    nvs_close(h);
}

static void apply_home(const char *ssid, const char *pass)
{
    snprintf(home_ssid, sizeof home_ssid, "%s", ssid);
    home_ip[0] = 0;
    have_home = ssid[0] != 0;
    stats.tries = 0;
    esp_wifi_disconnect();
    wifi_config_t sta = {0};
    snprintf((char *)sta.sta.ssid, sizeof sta.sta.ssid, "%s", ssid);
    snprintf((char *)sta.sta.password, sizeof sta.sta.password, "%s", pass);
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &sta));
    if (have_home) esp_wifi_connect();
}

/* The board answers to NET_HOSTNAME.local on both networks (multicast DNS), so it can
 * be found whatever address the router hands out: after a router restart Tile 1 came
 * back at a new one (2026-12-24). A second board on the same network finds the name
 * taken and answers to chessboard-2.local instead (mdns adds the number). */
static void start_mdns(void)
{
    esp_err_t err = mdns_init();
    if (err == ESP_OK) err = mdns_hostname_set(NET_HOSTNAME);
    if (err == ESP_OK) err = mdns_instance_name_set("Chess board");
    if (err == ESP_OK) {
        mdns_txt_item_t txt[] = {{"path", "/"}};
        err = mdns_service_add("Chess board", "_http", "_tcp", 80, txt, 1);
    }
    if (err == ESP_OK) printf("wifi: also at http://%s.local/\n", NET_HOSTNAME);
    else printf("wifi: no %s.local (%s)\n", NET_HOSTNAME, esp_err_to_name(err));
}

void net_start(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_ap();
    sta_if = esp_netif_create_default_wifi_sta();
    esp_netif_set_hostname(sta_if, NET_HOSTNAME);

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL));
    const esp_timer_create_args_t rt = {.callback = retry, .name = "wifi retry"};
    ESP_ERROR_CHECK(esp_timer_create(&rt, &retry_timer));

    snprintf(ap_ssid, sizeof ap_ssid, "%s", NET_AP_NAME);
    wifi_config_t ap = {.ap = {.channel = 6, .max_connection = 4, .authmode = WIFI_AUTH_WPA2_PSK}};
    ap.ap.ssid_len = strlen(ap_ssid);
    memcpy(ap.ap.ssid, ap_ssid, ap.ap.ssid_len);
    snprintf((char *)ap.ap.password, sizeof ap.ap.password, "%s", NET_AP_PASSWORD);

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_APSTA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &ap));
    char ssid[33], pass[65];
    load_home(ssid, pass);
    snprintf(home_ssid, sizeof home_ssid, "%s", ssid);
    have_home = ssid[0] != 0;
    wifi_config_t sta = {0};
    snprintf((char *)sta.sta.ssid, sizeof sta.sta.ssid, "%s", ssid);
    snprintf((char *)sta.sta.password, sizeof sta.sta.password, "%s", pass);
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &sta));
    ESP_ERROR_CHECK(esp_wifi_start());
    printf("wifi: access point %s (password %s), the app at http://192.168.4.1/\n", ap_ssid,
           NET_AP_PASSWORD);
    if (have_home) printf("wifi: joining %s\n", home_ssid);
    start_mdns();
    ESP_LOGI(TAG, "started");
}

void net_set_home(const char *ssid, const char *password)
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_str(h, "ssid", ssid);
        nvs_set_str(h, "pass", password);
        nvs_commit(h);
        nvs_close(h);
    }
    apply_home(ssid, password);
}

void net_info(char *a, size_t al, char *s, size_t sl, char *ip, size_t il)
{
    snprintf(a, al, "%s", ap_ssid);
    snprintf(s, sl, "%s", home_ssid);
    snprintf(ip, il, "%s", home_ip);
}

static int by_rssi(const void *a, const void *b)
{
    return ((const wifi_ap_record_t *)b)->rssi - ((const wifi_ap_record_t *)a)->rssi;
}

int net_scan(net_ap_t *out, int max)
{
    /* A station that is still trying to join can't scan: pause it meanwhile. */
    bool pause = have_home && !home_ip[0];
    scanning = true;
    if (pause) esp_wifi_disconnect();
    wifi_scan_config_t sc = {.show_hidden = false};
    esp_err_t err = ESP_FAIL;
    for (int i = 0; i < 6; i++) {
        err = esp_wifi_scan_start(&sc, true);      /* blocks for ~2 s */
        if (err != ESP_ERR_WIFI_STATE) break;
        vTaskDelay(pdMS_TO_TICKS(300));
    }
    int k = -1;
    if (err == ESP_OK) {
        uint16_t n = 0;
        esp_wifi_scan_get_ap_num(&n);
        wifi_ap_record_t *recs = calloc(n ? n : 1, sizeof *recs);
        if (recs) {
            esp_wifi_scan_get_ap_records(&n, recs);
            qsort(recs, n, sizeof *recs, by_rssi);
            k = 0;
            for (int i = 0; i < n && k < max; i++) {
                const char *s = (const char *)recs[i].ssid;
                bool dup = !s[0] || !strncasecmp(s, "CHESSBOARD", 10);   /* hidden, or a board (old ones too) */
                for (int j = 0; j < k && !dup; j++) dup = !strcmp(out[j].ssid, s);
                if (dup) continue;
                snprintf(out[k].ssid, sizeof out[k].ssid, "%s", s);
                out[k].rssi = recs[i].rssi;
                out[k].secure = recs[i].authmode != WIFI_AUTH_OPEN;
                k++;
            }
            free(recs);
        } else {
            esp_wifi_clear_ap_list();
        }
    } else {
        printf("wifi: scan failed: %s\n", esp_err_to_name(err));
    }
    scanning = false;
    /* Not only if it was paused: a drop during the scan skipped its retry. */
    if (have_home && !home_ip[0]) {
        stats.tries = 0;
        retry_later();
    }
    if (k >= 0) printf("wifi: scan found %d networks\n", k);
    return k;
}
