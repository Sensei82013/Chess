#include "store.h"
#include <string.h>
#include "esp_log.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "st25r100.h"

static const char *TAG = "store";
static const char *NS = "chess";

void store_init(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
}

/* A blob is only taken if it has exactly the size we write today. */
static bool get(const char *key, void *out, size_t size)
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READONLY, &h) != ESP_OK) return false;
    size_t len = 0;
    bool ok = nvs_get_blob(h, key, NULL, &len) == ESP_OK && len == size &&
              nvs_get_blob(h, key, out, &len) == ESP_OK;
    nvs_close(h);
    return ok;
}

static void put(const char *key, const void *data, size_t size)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NS, NVS_READWRITE, &h);
    if (err == ESP_OK) {
        err = nvs_set_blob(h, key, data, size);
        if (err == ESP_OK) err = nvs_commit(h);
        nvs_close(h);
    }
    if (err != ESP_OK) ESP_LOGE(TAG, "saving %s failed: %s", key, esp_err_to_name(err));
}

void store_load(settings_t *settings, piece_table_t *pieces)
{
    if (!get("settings", settings, sizeof *settings))
        *settings = (settings_t){.volume = 80, .brightness = 40, .led_budget_ma = 250,
                                 .show_danger = 1, .fields = TILE_COUNT};
    if (!get("pieces", pieces, sizeof *pieces) || pieces->count > PIECE_TABLE_MAX)
        memset(pieces, 0, sizeof *pieces);
}

void store_save_settings(const settings_t *settings)
{
    put("settings", settings, sizeof *settings);
}

/* Its own entry: growing settings_t would throw the saved settings away. */
void store_load_eq(eq_settings_t *eq)
{
    if (!get("eq", eq, sizeof *eq)) eq_default(eq);
    eq_clean(eq);
}

void store_save_eq(const eq_settings_t *eq) { put("eq", eq, sizeof *eq); }

void store_save_pieces(const piece_table_t *pieces)
{
    put("pieces", pieces, sizeof *pieces);
}

/* One byte pair per square, level and gain; 0xFF = not calibrated. */
void store_load_tuning(void)
{
    uint8_t t[SQUARE_COUNT][2];
    bool have = get("tuning", t, sizeof t);
    for (int s = 0; s < SQUARE_COUNT; s++) {
        bool set = have && t[s][0] < 15 && t[s][1] < 16;
        readers[s].home = set ? (tune_t){t[s][0], t[s][1]} : TUNE_DEFAULT;
        readers[s].calibrated = set;
        readers[s].tune = readers[s].home;
    }
}

void store_save_tuning(void)
{
    uint8_t t[SQUARE_COUNT][2];
    for (int s = 0; s < SQUARE_COUNT; s++) {
        t[s][0] = readers[s].calibrated ? readers[s].home.dres : 0xFF;
        t[s][1] = readers[s].calibrated ? readers[s].home.gain : 0xFF;
    }
    put("tuning", t, sizeof t);
}

/* One byte per square. */
void store_load_limits(void)
{
    uint8_t l[SQUARE_COUNT];
    bool have = get("limits", l, sizeof l);
    for (int s = 0; s < SQUARE_COUNT; s++)
        readers[s].limit = have && l[s] < 15 ? l[s] : DRIVE_LIMIT;
}

void store_save_limits(void)
{
    uint8_t l[SQUARE_COUNT];
    for (int s = 0; s < SQUARE_COUNT; s++) l[s] = readers[s].limit;
    put("limits", l, sizeof l);
}
