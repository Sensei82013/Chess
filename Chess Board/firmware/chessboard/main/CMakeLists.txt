idf_component_register(
    SRCS "main.c" "app.c" "bus.c" "st25r100.c" "scanner.c" "audio.c" "store.c" "console.c" "net.c" "web.c" "dns.c" "voice.c" "health.c" "calibrate.c"
    INCLUDE_DIRS "."
    EMBED_TXTFILES "web/index.html"
    EMBED_FILES "web/app.html.gz"
    PRIV_REQUIRES core console nvs_flash esp_timer esp_driver_gpio esp_driver_spi esp_driver_i2s
                  esp_wifi esp_netif esp_event esp_http_server app_update esp_app_format lwip esp_partition)
