/* A tiny DNS server for the board's own access point: every name a phone looks
 * up answers with the board's address, so the phone's "sign in to network"
 * check finds the board and opens its page (the web app) by itself. The board
 * gives no internet through its access point, so nothing is lost. */
#include "dns.h"
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"
#include "dnswire.h"
#include "net.h"

static const uint8_t AP_IP[4] = {NET_AP_IP};

static void dns_task(void *arg)
{
    int s = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    struct sockaddr_in me = {.sin_family = AF_INET, .sin_port = htons(53), .sin_addr.s_addr = htonl(INADDR_ANY)};
    if (s < 0 || bind(s, (struct sockaddr *)&me, sizeof me) < 0) {
        printf("dns: could not open port 53\n");
        if (s >= 0) close(s);
        vTaskDelete(NULL);
        return;
    }
    printf("dns: answering every name with %d.%d.%d.%d (captive portal)\n", AP_IP[0], AP_IP[1], AP_IP[2], AP_IP[3]);
    uint8_t buf[512];
    for (;;) {
        struct sockaddr_in from;
        socklen_t fl = sizeof from;
        int n = recvfrom(s, buf, sizeof buf - 16, 0, (struct sockaddr *)&from, &fl);
        if (n <= 0) continue;
        int len = dns_answer(buf, n, sizeof buf, AP_IP);
        if (len > 0) sendto(s, buf, len, 0, (struct sockaddr *)&from, fl);
    }
}

void dns_start(void)
{
    xTaskCreate(dns_task, "dns", 3072, NULL, 4, NULL);
}
