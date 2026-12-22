/* The web dashboard and its API, on port 80 of both Wi-Fi interfaces:
 *   GET  /            the dashboard (web/index.html)
 *   GET  /api/state   board, readers, tiles and game as JSON
 *   POST /api/cmd     a console command line; answers with what it printed
 *   POST /api/wifi    "ssid\npassword": join that home network
 *   POST /api/ota     a new chessboard.bin: written to the other app slot, then reboot
 * An updated firmware must stay up for 20 s (web_start marks it good then);
 * if it crashes before that, the bootloader goes back to the previous one. */
#ifndef WEB_H
#define WEB_H

void web_start(void);

#endif
