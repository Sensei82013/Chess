/* Captive-portal DNS answers (dnswire.c). */
#ifndef DNSWIRE_H
#define DNSWIRE_H
#include <stdbool.h>
#include <stdint.h>

/* Rewrites the DNS query in buf (n bytes) into its answer and returns the
 * answer's length, or 0 when the packet should get no reply. An A question
 * gets one record pointing at ip; other questions get an empty answer.
 * cap is buf's size and must leave 16 bytes beyond n. */
int dns_answer(uint8_t *buf, int n, int cap, const uint8_t ip[4]);

#endif
