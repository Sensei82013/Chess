#include "health.h"
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include "esp_attr.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs.h"

static const char *NS = "health";
#define MAGIC 0xC4E55B0Au

/* Lives in RTC memory, which keeps its contents through every restart except
 * a loss of power: how long the run had lasted, refreshed every few seconds. */
static RTC_NOINIT_ATTR struct { uint32_t magic, up_s, check; } rtc_up;

static restart_t log_[HEALTH_LOG];
static int log_n;
static uint32_t boots;

static void tick(void *arg)
{
    uint32_t up = (uint32_t)(esp_timer_get_time() / 1000000);
    rtc_up.magic = MAGIC;
    rtc_up.up_s = up;
    rtc_up.check = ~up ^ MAGIC;
}

const char *health_reason_name(uint8_t r)
{
    switch (r) {
    case ESP_RST_POWERON:    return "power on (it had no power)";
    case ESP_RST_EXT:        return "reset pin";
    case ESP_RST_SW:         return "restart (an update or a command)";
    case ESP_RST_PANIC:      return "crash";
    case ESP_RST_INT_WDT:    return "crash (interrupt watchdog)";
    case ESP_RST_TASK_WDT:   return "crash (task watchdog)";
    case ESP_RST_WDT:        return "crash (watchdog)";
    case ESP_RST_DEEPSLEEP:  return "woke from sleep";
    case ESP_RST_BROWNOUT:   return "brownout (the 3.3 V supply dipped)";
    case ESP_RST_USB:        return "reset over USB (the computer reset it)";
    case ESP_RST_JTAG:       return "reset over JTAG";
    case ESP_RST_PWR_GLITCH: return "power glitch";
    case ESP_RST_CPU_LOCKUP: return "crash (CPU lockup)";
    default:                 return "unknown";
    }
}

void health_start(void)
{
    uint8_t reason = (uint8_t)esp_reset_reason();
    bool known = rtc_up.magic == MAGIC && rtc_up.check == (~rtc_up.up_s ^ MAGIC) &&
                 reason != ESP_RST_POWERON;
    restart_t now = {.reason = reason, .prev_known = known, .prev_up_s = known ? rtc_up.up_s : 0};

    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) == ESP_OK) {
        nvs_get_u32(h, "boots", &boots);
        size_t size = sizeof log_;
        if (nvs_get_blob(h, "log", log_, &size) != ESP_OK || size != sizeof log_) memset(log_, 0, sizeof log_);
        now.boot = ++boots;
        memmove(&log_[1], &log_[0], sizeof log_ - sizeof log_[0]);
        log_[0] = now;
        nvs_set_u32(h, "boots", boots);
        nvs_set_blob(h, "log", log_, sizeof log_);
        nvs_commit(h);
        nvs_close(h);
    } else {
        log_[0] = now;
    }
    for (log_n = 0; log_n < HEALTH_LOG && log_[log_n].boot; log_n++) {}
    if (!log_n) log_n = 1;

    tick(NULL);
    const esp_timer_create_args_t args = {.callback = tick, .name = "uptime"};
    esp_timer_handle_t t;
    if (esp_timer_create(&args, &t) == ESP_OK) esp_timer_start_periodic(t, 5 * 1000000);

    char d[24];
    printf("start %u: %s", (unsigned)now.boot, health_reason_name(reason));
    if (now.prev_known) printf(", the run before lasted %s", health_duration(now.prev_up_s, d, sizeof d));
    printf("\n");
}

const char *health_duration(uint32_t s, char *buf, int len)
{
    if (s < 120) snprintf(buf, len, "%u s", (unsigned)s);
    else if (s < 3600) snprintf(buf, len, "%u min", (unsigned)(s / 60));
    else snprintf(buf, len, "%u h %u min", (unsigned)(s / 3600), (unsigned)(s % 3600 / 60));
    return buf;
}

uint32_t health_boots(void) { return log_[0].boot; }
const char *health_reason(void) { return health_reason_name(log_[0].reason); }

int health_log(restart_t *out, int max)
{
    int n = log_n < max ? log_n : max;
    memcpy(out, log_, n * sizeof *out);
    return n;
}
