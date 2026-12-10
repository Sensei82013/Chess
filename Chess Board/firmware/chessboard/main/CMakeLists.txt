idf_component_register(
    SRCS "main.c" "app.c" "bus.c" "st25r100.c" "scanner.c" "audio.c" "store.c" "console.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES core console nvs_flash esp_timer esp_driver_gpio esp_driver_spi esp_driver_i2s)
