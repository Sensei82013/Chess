#include "voice.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "audio.h"
#include "esp_heap_caps.h"
#include "esp_partition.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "nvs.h"
#include "voicepack.h"

#define APP_QUIET_MS 15000      /* the app counts as there for this long after a poll */

static const esp_partition_t *part;
static uint8_t *index_buf;
static vpack_t pack;
static bool ready;
static int voice = -1;
static char voice_id[17] = "pbp";
static SemaphoreHandle_t lock;
static volatile int64_t app_seen_us = -1000000000LL;
static size_t write_pos, write_total, erased;

static bool read_flash(uint32_t off, void *buf, size_t len)
{
    return part && esp_partition_read(part, off, buf, len) == ESP_OK;
}

static void load_saved_id(void)
{
    nvs_handle_t h;
    if (nvs_open("chess", NVS_READONLY, &h) != ESP_OK) return;
    size_t len = sizeof voice_id;
    if (nvs_get_str(h, "voice", voice_id, &len) != ESP_OK) strcpy(voice_id, "pbp");
    nvs_close(h);
}

static void save_id(void)
{
    nvs_handle_t h;
    if (nvs_open("chess", NVS_READWRITE, &h) != ESP_OK) return;
    if (nvs_set_str(h, "voice", voice_id) == ESP_OK) nvs_commit(h);
    nvs_close(h);
}

static void load(void)
{
    ready = false;
    free(index_buf);
    index_buf = NULL;
    uint8_t head[VP_HEADER_SIZE];
    if (!read_flash(0, head, sizeof head)) return;
    size_t need = vpack_index_size(head, sizeof head);
    if (!need || need > part->size) {
        printf("voice: no voice pack in flash (tools/voice/)\n");
        return;
    }
    index_buf = heap_caps_malloc(need, MALLOC_CAP_SPIRAM);
    if (!index_buf) index_buf = malloc(need);
    if (!index_buf || !read_flash(0, index_buf, need) || !vpack_open(&pack, index_buf, need) ||
        pack.data_off + pack.data_size > part->size) {
        printf("voice: the voice pack is damaged\n");
        return;
    }
    voice = vpack_voice(&pack, voice_id);
    if (voice < 0) voice = 0;
    audio_set_rate(pack.rate);
    audio_set_shaped(pack.flags & VP_FLAG_FLAT);
    ready = true;
    printf("voice: %u voices, %lu clips at %u Hz; speaking as %s\n", pack.voices, (unsigned long)pack.clips,
           pack.rate, vpack_voice_id(&pack, voice));
}

void voice_init(void)
{
    lock = xSemaphoreCreateMutex();
    part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "storage");
    audio_set_reader(read_flash);
    load_saved_id();
    if (part) load();
    else printf("voice: no \"storage\" partition\n");
}

bool voice_ready(void) { return ready; }
bool voice_shapeable(void) { return ready && (pack.flags & VP_FLAG_FLAT); }

const char *voice_get(void) { return ready ? vpack_voice_id(&pack, voice) : voice_id; }

bool voice_set(const char *id)
{
    if (!id || !*id) return false;
    xSemaphoreTake(lock, portMAX_DELAY);
    int v = ready ? vpack_voice(&pack, id) : -1;
    if (v >= 0 && v != voice) {
        voice = v;
        snprintf(voice_id, sizeof voice_id, "%s", id);
        save_id();
    }
    xSemaphoreGive(lock);
    return v >= 0;
}

static bool play(const int32_t *items, int n)
{
    audio_clip_t clips[VP_MAX_ITEMS];
    int m = 0;
    for (int i = 0; i < n && m < VP_MAX_ITEMS; i++) {
        if (items[i] < 0) {
            clips[m++] = (audio_clip_t){.off = (uint32_t)-items[i], .samples = 0};
            continue;
        }
        vp_clip_t c;
        if (!vpack_clip(&pack, items[i], &c)) return false;
        clips[m++] = (audio_clip_t){.off = pack.data_off + c.data, .samples = c.samples};
    }
    return audio_say(clips, m);
}

bool voice_say(const char *id, const char *text)
{
    if (!ready) return false;
    xSemaphoreTake(lock, portMAX_DELAY);
    int v = id && *id ? vpack_voice(&pack, id) : voice;
    if (v < 0) v = voice;
    int32_t items[VP_MAX_ITEMS];
    int n = vpack_resolve(&pack, v, text, items, VP_MAX_ITEMS);
    bool ok = n > 0 && play(items, n);
    xSemaphoreGive(lock);
    return ok;
}

bool voice_event(const char *event)
{
    if (!ready) return false;
    xSemaphoreTake(lock, portMAX_DELAY);
    int c = vpack_event(&pack, voice, event, esp_random());
    int32_t item = c;
    bool ok = c >= 0 && play(&item, 1);
    xSemaphoreGive(lock);
    return ok;
}

bool voice_move(const position_t *before, move_t m, chess_status_t after)
{
    char words[96];
    chess_move_words(before, m, after, words, sizeof words);
    return voice_say(NULL, words);
}

void voice_info(char *buf, size_t len)
{
    if (!ready) {
        snprintf(buf, len, "no voice pack (%s partition)", part ? "empty" : "no");
        return;
    }
    int n = snprintf(buf, len, "speaking as %s; %u Hz, %lu clips; voices:", vpack_voice_id(&pack, voice),
                     pack.rate, (unsigned long)pack.clips);
    for (int i = 0; i < pack.voices && n > 0 && (size_t)n < len; i++)
        n += snprintf(buf + n, len - n, " %s", vpack_voice_id(&pack, i));
}

/* ---- a new pack over Wi-Fi ---- */

bool voice_write_begin(size_t total)
{
    if (!part || !total || total > part->size) return false;
    xSemaphoreTake(lock, portMAX_DELAY);
    ready = false;                      /* nothing plays from flash while it changes */
    write_pos = 0;
    write_total = total;
    erased = 0;
    return true;
}

bool voice_write(const void *data, size_t len)
{
    if (write_pos + len > write_total) return false;
    size_t end = write_pos + len;
    while (erased < end) {              /* erase a block ahead of the writes */
        size_t blk = 65536;
        if (erased % blk || erased + blk > part->size) blk = 4096;
        if (esp_partition_erase_range(part, erased, blk) != ESP_OK) return false;
        erased += blk;
    }
    if (esp_partition_write(part, write_pos, data, len) != ESP_OK) return false;
    write_pos = end;
    return true;
}

bool voice_write_end(void)
{
    bool ok = write_pos == write_total;
    load();
    xSemaphoreGive(lock);
    return ok && ready;
}

void voice_app_seen(void) { app_seen_us = esp_timer_get_time(); }

bool voice_app_active(void) { return esp_timer_get_time() - app_seen_us < (int64_t)APP_QUIET_MS * 1000; }
