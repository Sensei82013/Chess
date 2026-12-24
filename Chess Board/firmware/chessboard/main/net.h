/* Wi-Fi. The board always runs its own access point (CHESSBOARD, address
 * 192.168.4.1) and, once given a home network, joins that too. The web
 * dashboard and over-the-air updates (web.c) answer on both. */
#ifndef NET_H
#define NET_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* One plain name on every board, so the box's printed QR code works for all of them
 * (a number on the end looked like a scam network). Two boards being set up in the
 * same room look like one network: set them up one at a time. */
#define NET_AP_NAME "CHESSBOARD"
#define NET_AP_PASSWORD "chessboard"     /* WPA2; at least 8 characters */
#define NET_AP_IP 192, 168, 4, 1         /* the access point's address (ESP-IDF default) */
#define NET_HOSTNAME "chessboard"        /* DHCP name, and http://chessboard.local/ (mDNS) */

typedef struct {
    char ssid[33];
    int8_t rssi;
    bool secure;
} net_ap_t;

void net_start(void);
/* Saves the home network and joins it. An empty ssid forgets it. */
void net_set_home(const char *ssid, const char *password);
/* "CHESSBOARD", the home SSID ("" if none), and the home address ("" until joined). */
void net_info(char *ap_ssid, size_t ap_len, char *home_ssid, size_t home_len, char *home_ip, size_t ip_len);

/* The home network since this start, so a board that went missing from Wi-Fi
 * can say afterwards whether, when and why it was dropped. */
typedef struct {
    uint32_t joins, drops;     /* times joined, and lost after joining */
    uint8_t last_reason;       /* why it was last lost (wifi_err_reason_t); 0 if never */
    uint32_t lost_at_s;        /* uptime when it was last lost */
    uint32_t joined_at_s;      /* uptime when it was last joined */
    uint32_t tries;            /* attempts since it was last joined, lost or set */
} net_stats_t;
void net_stats(net_stats_t *out);
const char *net_reason_name(uint8_t reason);

/* Scans for networks in reach, strongest first, one entry per name (hidden
 * networks and other boards left out). Returns the count, or -1 on failure.
 * Blocks for about two seconds. */
int net_scan(net_ap_t *out, int max);

#endif
