#include "board.h"
#include "motion.h"
#define PWM_TOP 400u                                /* 16 MHz / 400 = 40 kHz: above hearing */

static volatile uint32_t ms_count;
static void (*volatile tick)(void);

void SysTick_Handler(void) { ms_count++; }
void EXTI0_1_IRQHandler(void) { EXTI_FPR1 = 1; }
void LPTIM1_IRQHandler(void) { LPTIM1_ICR = LPTIM1_ICR_ARRMCF; }
void TIM14_IRQHandler(void) { TIM14_SR = 0; if (tick) tick(); }

uint32_t millis(void) { return ms_count; }
void delay_ms(uint32_t ms) { uint32_t t = ms_count; while (ms_count - t <= ms) __asm volatile("wfi"); }
void delay_us(uint32_t us) { for (uint32_t n = us * 4; n; n--) __asm volatile("nop"); }   /* at least */
void watchdog(void) { IWDG_KR = 0xAAAA; }

/* mode: 0 in, 1 out, 2 alternate, 3 analog */
static void pin(volatile uint32_t *moder, volatile uint32_t *afrl, int n, int mode, int af)
{
    volatile uint32_t *a = n < 8 ? afrl : afrl + 1;
    int s = 4 * (n & 7);
    *a = (*a & ~(15u << s)) | (uint32_t)af << s;
    *moder = (*moder & ~(3u << (2 * n))) | (uint32_t)mode << (2 * n);
}
#define PA(n, m, af) pin(&GPIOA_MODER, &GPIOA_AFRL, n, m, af)
#define PB(n, m, af) pin(&GPIOB_MODER, &GPIOB_AFRL, n, m, af)
#define PC(n, m, af) pin(&GPIOC_MODER, &GPIOC_AFRL, n, m, af)
static void pa(int n, int v) { GPIOA_BSRR = 1u << (v ? n : n + 16); }
static void pb(int n, int v) { GPIOB_BSRR = 1u << (v ? n : n + 16); }

void board_init(void)
{
    RCC_IOPENR = RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN | RCC_IOPENR_GPIOCEN;
    RCC_APBENR1 = RCC_APBENR1_PWREN | RCC_APBENR1_TIM2EN | RCC_APBENR1_TIM3EN | RCC_APBENR1_I2C1EN | RCC_APBENR1_LPTIM1EN;
    RCC_APBENR2 = RCC_APBENR2_TIM14EN | RCC_APBENR2_ADCEN;
    (void)RCC_APBENR2;
    IWDG_KR = 0xCCCC; IWDG_KR = 0x5555; IWDG_PR = 6; IWDG_RLR = 4095; IWDG_KR = 0xAAAA;   /* ~32 s, also while asleep */

    SYST_RVR = CPU_HZ / 1000 - 1; SYST_CVR = 0; SYST_CSR = 7;

    /* outputs start in their safe state: motors, boost and LEDs off */
    pa(6, 0); pa(4, 0); pa(15, 1); pa(8, 1); pb(3, 0); pb(5, 0);
    GPIOA_OTYPER |= 1u << 8;                        /* LED_N only ever pulls down: its LED hangs on 5 V */
    GPIOA_PUPDR = (GPIOA_PUPDR & ~3u) | 1u;         /* FD is open drain: pull-up */
    PA(0, 0, 0); PA(4, 1, 0); PA(6, 1, 0); PA(8, 1, 0); PA(15, 1, 0);
    PB(3, 1, 0); PB(5, 1, 0);
    drive_power(0);
    PA(11, 3, 0); PA(12, 3, 0);

    /* motor PWM: both inputs of a driver high = brake, so a coil's voltage is the share of time ONE input is low */
    TIM2_PSC = TIM3_PSC = 0; TIM2_ARR = TIM3_ARR = PWM_TOP - 1;
    TIM2_CCMR1 = TIM3_CCMR1 = 6u << TIM2_CCMR1_OC1M | TIM2_CCMR1_OC1PE | 6u << TIM2_CCMR1_OC2M | TIM2_CCMR1_OC2PE;
    TIM2_CCMR2 = TIM3_CCMR2 = 6u << TIM2_CCMR2_OC3M | TIM2_CCMR2_OC3PE | 6u << TIM2_CCMR2_OC4M | TIM2_CCMR2_OC4PE;
    TIM2_CCER = TIM3_CCER = TIM2_CCER_CC1E | TIM2_CCER_CC2E | TIM2_CCER_CC3E | TIM2_CCER_CC4E;
    TIM2_CR1 = TIM3_CR1 = TIM2_CR1_CEN | TIM2_CR1_ARPE;

    TIM14_PSC = 0; TIM14_ARR = CPU_HZ / TICK_HZ - 1; TIM14_DIER = TIM14_DIER_UIE;

    RCC_CSR |= RCC_CSR_LSION; while (!(RCC_CSR & RCC_CSR_LSIRDY)) { }
    RCC_CCIPR = (RCC_CCIPR & ~(3u << RCC_CCIPR_LPTIM1SEL)) | 1u << RCC_CCIPR_LPTIM1SEL;   /* sleep timer on the 32 kHz LSI */
    LPTIM1_CFGR = 5u << LPTIM1_CFGR_PRESC;          /* /32: 1 kHz */
    LPTIM1_IER = LPTIM1_IER_ARRMIE;
    EXTI_FTSR1 |= 1; EXTI_FPR1 = 1; EXTI_IMR1 |= 1u | EXTI_IMR1_IM29;     /* line 0 = PA0 (port A is the default), 29 = LPTIM1 */
    NVIC_ISER = 1u << IRQ_EXTI0_1 | 1u << 17 /* LPTIM1 */ | 1u << IRQ_TIM14;
    __asm volatile("cpsie i");
}

int field_present(void) { return !(GPIOA_IDR & 1); }
void led(int on) { pa(15, !on); }

void tag_power(int on)
{
    if (on) { pb(5, 1); PB(6, 2, 6); PB(7, 2, 6); GPIOB_OTYPER |= 3u << 6; delay_us(1500); }
    else { PB(6, 3, 0); PB(7, 3, 0); pb(5, 0); }
}

void board_sleep(uint32_t ms, int wake_on_field)
{
    if (ms > 60000) ms = 60000;
    if (wake_on_field && field_present()) return;
    SYST_CSR = 0;
    LPTIM1_CR = LPTIM1_CR_ENABLE;
    LPTIM1_ICR = 0x7F; LPTIM1_ARR = ms ? ms : 1;
    while (!(LPTIM1_ISR & LPTIM1_ISR_ARROK)) { }
    LPTIM1_ICR = 0x7F;
    __asm volatile("cpsid i");                      /* a wake-up between the check and the sleep is not lost */
    EXTI_FPR1 = 1; NVIC_ICPR = 1u << IRQ_EXTI0_1 | 1u << 17;
    if (!wake_on_field) EXTI_IMR1 &= ~1u;
    LPTIM1_CR = LPTIM1_CR_ENABLE | LPTIM1_CR_SNGSTRT;
    PWR_CR1 = (PWR_CR1 & ~(7u << PWR_CR1_LPMS)) | 1u << PWR_CR1_LPMS;     /* Stop 1 */
    SCB_SCR |= 4;
    if (!(wake_on_field && field_present())) __asm volatile("dsb\n wfi\n isb");
    SCB_SCR &= ~4u;
    __asm volatile("cpsie i");
    __asm volatile("nop\n nop");
    EXTI_IMR1 |= 1u;
    LPTIM1_CR = 0;
    SYST_CVR = 0; SYST_CSR = 7;
    ms_count += ms;                                 /* roughly: enough for the time-outs here */
}

static uint32_t adc(uint32_t channel)
{
    uint32_t sum = 0;
    ADC_ISR = ADC_ISR_CCRDY; ADC_CHSELR = 1u << channel;
    while (!(ADC_ISR & ADC_ISR_CCRDY)) { }
    for (int i = 0; i < 8; i++) {
        ADC_CR |= ADC_CR_ADSTART;
        while (!(ADC_ISR & ADC_ISR_EOC)) { }
        sum += ADC_DR;
    }
    return sum;                                     /* 8 readings added up */
}

static void adc_on(void)
{
    ADC_CFGR2 = 1u << ADC_CFGR2_CKMODE;             /* clock = 16 MHz / 2 */
    ADC_CR = ADC_CR_ADVREGEN; delay_us(30);
    ADC_CR |= ADC_CR_ADCAL; while (ADC_CR & ADC_CR_ADCAL) { }
    delay_us(2);
    ADC_CCR = ADC_CCR_VREFEN;
    ADC_SMPR = 7u << ADC_SMPR_SMP1;                 /* 160 clocks = 20 us: the reference needs 4 or more */
    ADC_ISR = ADC_ISR_ADRDY; ADC_CR |= ADC_CR_ADEN; while (!(ADC_ISR & ADC_ISR_ADRDY)) { }
    delay_us(20);
}

static void adc_off(void)
{
    ADC_CR |= ADC_CR_ADDIS; while (ADC_CR & ADC_CR_ADEN) { }
    ADC_CR = 0; ADC_CCR = 0;
}

uint16_t vcap_mv(void)
{
    adc_on();
    uint32_t v = adc(13);
    adc_off();
    return v ? (uint16_t)(3000u * 8 * VREFINT_CAL / v) : 0;
}

void line_read(int16_t *front, int16_t *back)
{
    pa(4, 1); adc_on(); delay_ms(1);
    int32_t f0 = (int32_t)adc(15), b0 = (int32_t)adc(16);
    pa(8, 0); delay_ms(1);
    int32_t f1 = (int32_t)adc(15), b1 = (int32_t)adc(16);
    pa(8, 1); adc_off(); pa(4, 0);
    *front = (int16_t)((f1 - f0) / 8); *back = (int16_t)((b1 - b0) / 8);     /* room light taken off */
}

/* one coil: volts -PWM_TOP..PWM_TOP. (IN1, IN2) = (1, 1) brakes, so IN2 low part of the time drives one way */
static void bridge(volatile uint32_t *in1, volatile uint32_t *in2, int32_t v)
{
    *in1 = v < 0 ? (uint32_t)((int32_t)PWM_TOP + v) : PWM_TOP;
    *in2 = v > 0 ? (uint32_t)((int32_t)PWM_TOP - v) : PWM_TOP;
}

void coil(int motor, int32_t u, int power)
{
    int32_t k = (int32_t)PWM_TOP * power / 100, a = wave(u + 64) * k >> 15, b = wave(u) * k >> 15;
    if (motor == 0) { bridge(&TIM2_CCR2, &TIM2_CCR3, a); bridge(&TIM2_CCR4, &TIM2_CCR1, b); }
    else            { bridge(&TIM3_CCR2, &TIM3_CCR3, a); bridge(&TIM3_CCR4, &TIM3_CCR1, b); }
}

void drive_power(int on)
{
    static const uint8_t A[4] = {1, 2, 3, 5};
    if (on) {
        coil(0, 0, 0); coil(1, 0, 0);
        pb(3, 1); delay_ms(4);                      /* the 5 V comes up */
        for (int i = 0; i < 4; i++) PA(A[i], 2, 2);
        PA(7, 2, 1); PB(0, 2, 1); PB(1, 2, 1); PC(6, 2, 1);
        pa(6, 1); delay_ms(1);
    } else {
        pa(6, 0);
        GPIOA_BSRR = (1u << 1 | 1u << 2 | 1u << 3 | 1u << 5 | 1u << 7) << 16; GPIOB_BSRR = 3u << 16; GPIOC_BSRR = 1u << 22;
        for (int i = 0; i < 4; i++) PA(A[i], 1, 0);
        PA(7, 1, 0); PB(0, 1, 0); PB(1, 1, 0); PC(6, 1, 0);
        pb(3, 0);
    }
}

void tick_start(void (*f)(void)) { tick = f; TIM14_EGR = TIM14_EGR_UG; TIM14_SR = 0; TIM14_CR1 = TIM14_CR1_CEN; }
void tick_stop(void) { TIM14_CR1 = 0; tick = 0; }
