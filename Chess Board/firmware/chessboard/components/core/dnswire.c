/* DNS wire format for the captive portal: one question in, one A record out.
 * Pure byte work, so it runs in the host tests (dns.c does the networking). */
#include "dnswire.h"
#include <string.h>

/* Turns a query in buf (n bytes) into its answer, in place. Returns the
 * answer's length, or 0 to stay silent. buf must have 16 bytes to spare.
 * Every A query is answered with ip. */
int dns_answer(uint8_t *buf, int n, int cap, const uint8_t ip[4])
{
    if (n < 12 || cap < n + 16) return 0;
    if (buf[2] & 0x80) return 0;                         /* a response, not a query */
    if ((buf[2] & 0x78) != 0) return 0;                  /* only standard queries */
    if (buf[4] != 0 || buf[5] != 1) return 0;            /* exactly one question */
    int p = 12;
    while (p < n && buf[p]) {
        if (buf[p] & 0xC0) return 0;                     /* no compression in a question */
        p += buf[p] + 1;
    }
    if (p + 5 > n) return 0;
    p++;                                                 /* the name's closing zero */
    int qtype = buf[p] << 8 | buf[p + 1];
    int qclass = buf[p + 2] << 8 | buf[p + 3];
    p += 4;
    int len = p;                                         /* header + question; extras dropped */
    bool a = qtype == 1 && qclass == 1;
    buf[2] = 0x84 | (buf[2] & 0x01);                     /* response, authoritative, keep RD */
    buf[3] = 0x80;                                       /* recursion available, no error */
    buf[6] = 0; buf[7] = a ? 1 : 0;                      /* answers */
    buf[8] = buf[9] = buf[10] = buf[11] = 0;             /* no authority or extra records */
    if (a) {
        const uint8_t rr[16] = {0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 30, 0, 4,
                                ip[0], ip[1], ip[2], ip[3]};
        memcpy(buf + len, rr, sizeof rr);
        len += sizeof rr;
    }
    return len;
}
