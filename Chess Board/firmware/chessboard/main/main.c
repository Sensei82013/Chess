/* Chess board firmware for the ESP32-S3 on the master tile (A1-D4). */
#include <stdio.h>
#include "app.h"
#include "audio.h"
#include "bus.h"
#include "console.h"
#include "dns.h"
#include "health.h"
#include "net.h"
#include "web.h"
#include "scanner.h"
#include "store.h"
#include "voice.h"

void app_main(void)
{
    printf("\nChess board firmware\n");
    store_init();
    health_start();
    store_load(&app.settings, &app.pieces);
    store_load_limits();
    store_load_tuning();
    ESP_ERROR_CHECK(bus_init());
    audio_init();
    audio_set_volume(app.settings.volume);
    store_load_eq(&app.eq);
    audio_set_eq(&app.eq);
    voice_init();
    app_start();
    audio_play(SND_READY);
    printf("%d readers working, %u pieces known. Type 'help'.\n", scanner_working_readers(),
           app.pieces.count);
    console_start();
    net_start();
    dns_start();
    web_start();
}
