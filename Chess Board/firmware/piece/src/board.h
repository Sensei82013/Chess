/* The piece's drive board (PCBs/product/Piece Drive): pins, power, motors, sensors. STM32G031G8U6 at 16 MHz (HSI).
 *
 *   PA0   FD        field detect of the NFC tag, open drain, low = a reader's field is there
 *   PA1   ML_A1     AF2 TIM2_CH2      left motor, coil A, driver IN1
 *   PA2   ML_A2     AF2 TIM2_CH3                          driver IN2
 *   PA3   ML_B1     AF2 TIM2_CH4      left motor, coil B
 *   PA5   ML_B2     AF2 TIM2_CH1
 *   PA7   MR_A1     AF1 TIM3_CH2      right motor, coil A
 *   PB0   MR_A2     AF1 TIM3_CH3
 *   PB1   MR_B1     AF1 TIM3_CH4      right motor, coil B
 *   PC6   MR_B2     AF1 TIM3_CH1
 *   PA6   DRV_SLEEP high = motor drivers on (100k down in the drivers)
 *   PA4   SENS_PWR  high = the two phototransistors have supply
 *   PA8   LED_N     low = the two red line LEDs are lit (they hang on the 5 V, so the boost must run)
 *   PA11  PD_F      ADC channel 15, front line sensor
 *   PA12  PD_B      ADC channel 16, back line sensor
 *   PA15  STAT      low = status LED on
 *   PB3   BOOST_EN  high = 5 V for the motors
 *   PB4   SHUNT     left alone: the over-voltage chip drives it. High would short the charging coil
 *   PB5   VTAG      high = supply for the tag's I2C side and its pull-ups
 *   PB6   SCL       AF6 I2C1_SCL
 *   PB7   SDA       AF6 I2C1_SDA
 */
#ifndef BOARD_H
#define BOARD_H
#include <stdint.h>
#include "regs.h"
#define CPU_HZ 16000000u

void board_init(void);
void watchdog(void);
uint32_t millis(void);
void delay_ms(uint32_t ms);
void delay_us(uint32_t us);

int field_present(void);
void board_sleep(uint32_t ms, int wake_on_field);   /* deep sleep; returns early when a reader's field appears */
void led(int on);
void tag_power(int on);

uint16_t vcap_mv(void);                             /* supercapacitor voltage */
void line_read(int16_t *front, int16_t *back);      /* light from the line LEDs, 0..4095; needs drive_power(1) */

void drive_power(int on);                           /* 5 V and the motor drivers */
void coil(int motor, int32_t u, int power);         /* 0 left, 1 right; u = position in 1/64 step; power in % */
void tick_start(void (*f)(void));                   /* f runs TICK_HZ times a second */
void tick_stop(void);
#endif
