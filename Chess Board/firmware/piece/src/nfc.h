/* The NT3H2111 tag from the piece's side (I2C). */
#ifndef NFC_H
#define NFC_H
#include <stdint.h>
int nfc_read(uint8_t block, uint8_t *b);            /* 16 bytes; 0 = the tag didn't answer (a reader may be using it) */
int nfc_write(uint8_t block, const uint8_t *b);     /* waits until the tag has stored it */
void nfc_release(void);                             /* give the memory back to the reader */
#endif
