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

/* Scans for networks in reach, strongest first, one entry per name (hidden
 * networks and other boards left out). Returns the count, or -1 on failure.
 * Blocks for about two seconds. */
int net_scan(net_ap_t *out, int max);

#endif
