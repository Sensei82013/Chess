/* Minimal Cortex-M0+ start-up for the STM32G031: vector table, .data/.bss. */
#include <stdint.h>
#include <stddef.h>
extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
int main(void);
void Default_Handler(void) { for (;;) { } }         /* the watchdog gets it out */
void Reset_Handler(void);
void SysTick_Handler(void); void EXTI0_1_IRQHandler(void); void LPTIM1_IRQHandler(void); void TIM14_IRQHandler(void);
#define D Default_Handler
__attribute__((section(".isr_vector"), used)) static void (*const vectors[48])(void) = {
    (void (*)(void))&_estack, Reset_Handler, D, D, 0, 0, 0, 0, 0, 0, 0, D, 0, 0, D, SysTick_Handler,
    D, D, D, D, D, EXTI0_1_IRQHandler, D, D,        /* 0..7 */
    D, D, D, D, D, D, D, D,                         /* 8..15 */
    D, LPTIM1_IRQHandler, D, TIM14_IRQHandler, D, D, D, D,   /* 16..23 */
    D, D, D, D, D, D, D, D };                       /* 24..31 */
void Reset_Handler(void)
{
    uint32_t *s = &_sidata, *d = &_sdata;
    while (d < &_edata) *d++ = *s++;
    for (d = &_sbss; d < &_ebss; ) *d++ = 0;
    main();
    for (;;) { }
}
void *memset(void *d, int c, size_t n) { uint8_t *p = d; while (n--) *p++ = (uint8_t)c; return d; }
void *memcpy(void *d, const void *s, size_t n) { uint8_t *p = d; const uint8_t *q = s; while (n--) *p++ = *q++; return d; }
