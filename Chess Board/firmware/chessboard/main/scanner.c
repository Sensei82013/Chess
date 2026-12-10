#include "scanner.h"
#include "bus.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "st25r100.h"

static const char *TAG = "scan";
static int max_fields = TILE_COUNT;

static int tile_square(int tile, int slot)
{
    const char *name = TILE_MAP[tile].name;                 /* "A1-D4" */
    return SQ(name[0] - 'A' + slot % 4, name[1] - '1' + slot / 4);
}

int scanner_bring_up_tile(int tile)
{
    int good = 0;
    bus_reset_readers(tile);
    for (int slot = 0; slot < SCAN_SLOTS; slot++) {
        int sq = tile_square(tile, slot);
        readers[sq].dres = 0;
        good += st_bring_up(sq);
    }
    bus_deselect();
    ESP_LOGI(TAG, "tile %s: %d of %d readers working", TILE_MAP[tile].name, good, READERS_PER_TILE);
    return good;
}

void scanner_start(void)
{
    uint8_t mask = bus_probe_tiles();
    if (!mask) ESP_LOGW(TAG, "no tile expander answers");
    for (int t = 0; t < TILE_COUNT; t++)
        if (mask & (1 << t)) scanner_bring_up_tile(t);
}

void scanner_set_fields(int n)
{
    max_fields = n < 1 ? 1 : n > TILE_COUNT ? TILE_COUNT : n;
}

int scanner_working_readers(void)
{
    int n = 0;
    for (int t = 0; t < TILE_COUNT; t++)
        for (int s = 0; s < SCAN_SLOTS; s++)
            n += (bus_present() & (1 << t)) && readers[tile_square(t, s)].ok;
    return n;
}

static void poll_group(const int *sq, int n, scan_report_t report)
{
    bool live[TILE_COUNT];
    for (int i = 0; i < n; i++) st_wake(sq[i]);
    vTaskDelay(pdMS_TO_TICKS(2));
    for (int i = 0; i < n; i++) {
        live[i] = st_ready(sq[i]);
        if (live[i]) st_field(sq[i], true);
        else readers[sq[i]].ok = false;                     /* maintenance restarts it */
    }
    bus_deselect();
    vTaskDelay(pdMS_TO_TICKS(6));                           /* >= 5 ms for the tag to power up */
    for (int i = 0; i < n; i++) {
        tag_uid_t uid = {0};
        read_t result = READ_FAULT;
        if (live[i] && st_field_survived(sq[i])) {
            result = st_poll_tag(sq[i], &uid);
            st_field(sq[i], false);                         /* resets the tag for next time */
            st_sleep(sq[i]);
        }
        report(sq[i], result, &uid);
    }
    bus_deselect();
}

void scanner_slot(int slot, scan_report_t report)
{
    int group[TILE_COUNT], n = 0;
    for (int t = 0; t < TILE_COUNT; t++) {
        int sq = tile_square(t, slot);
        if (!(bus_present() & (1 << t)) || !readers[sq].ok) {
            report(sq, READ_FAULT, NULL);
            continue;
        }
        group[n++] = sq;
        if (n == max_fields) {
            poll_group(group, n, report);
            n = 0;
        }
    }
    if (n) poll_group(group, n, report);
}

void scanner_maintain(uint32_t now_ms)
{
    static uint32_t last_check, last_probe, last_retry;
    static int retry_next;
    if (now_ms - last_check >= 2000) {
        last_check = now_ms;
        for (int t = 0; t < TILE_COUNT; t++)
            if (bus_present() & (1 << t)) bus_check_tile(t);
    }
    if (bus_present() != (1 << TILE_COUNT) - 1 && now_ms - last_probe >= 5000) {
        last_probe = now_ms;
        uint8_t before = bus_present(), now = bus_probe_tiles();
        for (int t = 0; t < TILE_COUNT; t++)
            if ((now & ~before) & (1 << t)) scanner_bring_up_tile(t);
    }
    if (now_ms - last_retry >= 1000) {                      /* one failed reader at a time */
        last_retry = now_ms;
        for (int i = 0; i < SQUARE_COUNT; i++) {
            int sq = (retry_next + i) % SQUARE_COUNT, tile, code;
            tile_map_locate(sq, &tile, &code);
            if (readers[sq].ok || !(bus_present() & (1 << tile))) continue;
            st_bring_up(sq);
            bus_deselect();
            retry_next = sq + 1;
            break;
        }
    }
}
