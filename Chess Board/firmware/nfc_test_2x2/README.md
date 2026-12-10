# NFC 2x2 test firmware: tag presence

Bare-metal C for the test board's **STM32G070RBT6**. No HAL or CubeMX project:
registers only, about 4 KB. It checks that the four ST25R100 readers work and
that a tag can be read on each square.

## What it does

- At start-up the LED (D1) blinks 3 times, then each reader is self-tested:
  - its identity register over SPI;
  - the 27.12 MHz oscillator starting;
  - the regulator adjusting;
  - its IRQ line going high.
- Then it polls **A2, B2, A1, B1 in turn**. For each square it:
  1. turns that square's field on;
  2. waits 5 ms so the tag can power up (the ISO14443 guard time);
  3. sends **WUPA** (ISO14443A);
  4. if a tag answers, runs anticollision and SELECT to read its UID;
  5. turns the field off.

  Only one field is on at a time. A full round takes about 35 ms.
- **The LED is on while a tag answers on any square** and off when none does.
- **The LED blinks fast (5 Hz)** if no reader answers on SPI. It retries every 2 s.
- The **ST-Link's virtual COM port** (115200 8N1) prints:
  - the self-test of each reader;
  - every change, e.g. `A1: TAG  uid 04:A2:3B:1C:55:61:80  atqa 4400  sak 00`
    or `A1: no tag`.

Tags: NTAG213/215 (Shop NFC 22 mm, Dedoda 25 mm) are ISO14443A, so they answer.

## Build and flash

The scripts use the GCC inside STM32CubeIDE and STM32CubeProgrammer's CLI,
both already on this PC.

```powershell
& "Chess Board\firmware\nfc_test_2x2\build.ps1"
& "Chess Board\firmware\nfc_test_2x2\flash.ps1"
```

`build.ps1 -Flash` does both. Before flashing, check these:

- **Power the board from its USB-C.** The ST-Link only senses 3.3 V; it
  doesn't power the board.
- **The STDC14 ribbon cable must have pin 1 at the silkscreen tick.**
- **To see the text output**, open the ST-Link's COM port at 115200 baud
  (STM32CubeIDE's terminal, PuTTY, or `screen`).
  - The UART is on PA2 (TX) and PA3 (RX). STDC14 pin 14 is wired to the MCU's TX.
  - If you see nothing, the two VCP pins may be the other way round. The LED
    still works without the UART.

## Found on the first board (2026-11-26)

- **The correlator decimation `dec_f` must be 2, not the chip's default 3.**
  Register 0x0D, bits 2:0.
  - At 3, the tag's subcarrier is detected (`I_subc_start`) but no frame is ever
    decoded, so you only get no-response timeouts.
  - At 2, ATQA `44 00` decodes every time.
  - `st_init` sets it on every reader.
- **B2 resets itself when its field is on at full drive.** Register 0 drops to
  0 and the oscillator stops.
  - This happens even with the driver supply capped at 2.9 V, so it's
    hardware: likely a short or a wrong part in B2's antenna path, or weak
    decoupling.
  - The firmware works around it: init steps the driver resistance up until
    the chip survives (B2 needs `d_res` 11).
  - At `d_res` 11–12 the tag on B2 reads 8 times out of 10 per WUPA. At 13 and
    above the field is too weak to power the tag.
- **The first tag read:** NTAG on B2, UID `04:CC:9A:51:D9:2A:81`.
- **A2, A1 and B1 transmit at full drive** but haven't been tested with a tag yet.

## Console (for tuning)

The VCP also takes commands, one per line. Numbers are hex; `n` is 0–3 for
A2, B2, A1, B1. Every reply ends with `OK` or `ERR`.

| Command | What it does |
|---|---|
| `a 0` / `a 1` | Stop / restart the poll loop |
| `d n` | Dump reader n's registers |
| `r n RR` | Read register RR |
| `w n RR VV` | Write VV to register RR |
| `c n CC` | Send direct command CC |
| `f n 0`/`1` | Turn the field off / on |
| `D n V` | Set the driver resistance `d_res` to V and re-initialise |
| `i n` | Re-initialise reader n |
| `p n [k] [g]` | Field on, wait g ms (default 5), send k WUPAs, print the result, IRQ bits, status and bytes received |
| `q n` | I/Q and RF-level measurement with the field on |

## If a square doesn't read

- **Self-test says NO ANSWER:** check that square's chip select (PB0/PB1/PB2/PB10),
  MISO, 3.3 V on the reader, and RD_RESET (PA8). PA8 must be low to run.
- **Self-test says IRQ pin never went high:** check that square's IRQ line
  (PB3–PB6). The firmware falls back to polling over SPI, so reads still work.
- **Reader OK, but no tag is found:** the antenna matching values are ST's
  demo-board values, not tuned for our coil. The simulator predicts they
  resonate near 17.2 MHz instead of 13.56 MHz (`tools/nfc_sim`), so the field
  may be weak.
  - Lay the tag flat on the coil's centre.
  - Next, measure and retune with the AD2 (`tools/ad2`), then try again.
- The receiver uses the chip's power-up defaults for gain, squelch and
  correlator, which suit ISO14443A at 106 kbit/s. If tags are seen but the
  answers show errors, those are the settings to tune.

## Files

| File | What |
|---|---|
| `src/board.c/.h` | Clock (HSI16, 16 MHz), pin map, SPI1 (mode 1, 2 MHz), USART2, SysTick |
| `src/st25r100.c/.h` | ST25R100 registers and commands (DS14139 rev 5); init, field, transceive; ISO14443A WUPA and UID read |
| `src/main.c` | Self-test (with automatic driver step-down), the poll loop, LED and UART reporting |
| `src/console.c` | Serial console for live register tuning |
| `src/startup.c`, `stm32g070rb.ld` | Vector table, start-up code, memory map |
| `build/` | `nfc_test_2x2.elf`, `.hex` and `.bin` (rebuilt by `build.ps1`) |
