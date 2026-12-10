# Builds the NFC 2x2 test firmware with the GCC that ships inside STM32CubeIDE.
#   build\nfc_test_2x2.elf / .hex / .bin
# Add -Flash to program the board through the ST-Link afterwards (see flash.ps1).
param([switch]$Flash)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

$plugins = Get-ChildItem "C:\ST" -Directory -Filter "STM32CubeIDE_*" -ErrorAction SilentlyContinue |
    ForEach-Object { Join-Path $_.FullName "STM32CubeIDE\plugins" } | Where-Object { Test-Path $_ }
$gccDir = $plugins | ForEach-Object { Get-ChildItem $_ -Directory -Filter "*gnu-tools-for-stm32*" } |
    Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName "tools\bin" } |
    Where-Object { Test-Path (Join-Path $_ "arm-none-eabi-gcc.exe") } | Select-Object -First 1
if (-not $gccDir) {
    $g = Get-Command arm-none-eabi-gcc -ErrorAction SilentlyContinue
    if (-not $g) { Write-Error "arm-none-eabi-gcc not found (install STM32CubeIDE or the Arm GNU toolchain)"; exit 1 }
    $gccDir = Split-Path -Parent $g.Source
}
$gcc = Join-Path $gccDir "arm-none-eabi-gcc.exe"
$objcopy = Join-Path $gccDir "arm-none-eabi-objcopy.exe"
$size = Join-Path $gccDir "arm-none-eabi-size.exe"

$out = Join-Path $here "build"
New-Item -ItemType Directory -Force $out | Out-Null
$elf = Join-Path $out "nfc_test_2x2.elf"
$src = Get-ChildItem (Join-Path $here "src") -Filter *.c | ForEach-Object { $_.FullName }

& $gcc -mcpu=cortex-m0plus -mthumb -Os -g3 -std=c11 -Wall -Wextra `
    -ffreestanding -ffunction-sections -fdata-sections -nostdlib `
    -T (Join-Path $here "stm32g070rb.ld") "-Wl,--gc-sections,-Map=$out\nfc_test_2x2.map" `
    -o $elf @src -lgcc
if ($LASTEXITCODE -ne 0) { Write-Error "Build failed"; exit 1 }
& $objcopy -O ihex $elf (Join-Path $out "nfc_test_2x2.hex")
& $objcopy -O binary $elf (Join-Path $out "nfc_test_2x2.bin")
& $size $elf
"Built $elf"

if ($Flash) { & (Join-Path $here "flash.ps1") }
