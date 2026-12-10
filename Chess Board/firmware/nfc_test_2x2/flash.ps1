# Programs build\nfc_test_2x2.elf over SWD with STM32CubeProgrammer's CLI
# (the copy inside STM32CubeIDE), verifies it and resets the chip.
# The board must be powered from its own USB-C: the ST-Link only senses 3.3 V.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$elf = Join-Path $here "build\nfc_test_2x2.elf"
if (-not (Test-Path $elf)) { Write-Error "Run build.ps1 first"; exit 1 }

$cli = @(
    Get-ChildItem "C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe" -ErrorAction SilentlyContinue
    Get-ChildItem "C:\ST" -Directory -Filter "STM32CubeIDE_*" -ErrorAction SilentlyContinue |
        ForEach-Object { Get-ChildItem (Join-Path $_.FullName "STM32CubeIDE\plugins") -Directory -Filter "*cubeprogrammer*" } |
        Sort-Object Name -Descending |
        ForEach-Object { Get-Item (Join-Path $_.FullName "tools\bin\STM32_Programmer_CLI.exe") -ErrorAction SilentlyContinue }
) | Select-Object -First 1
if (-not $cli) { Write-Error "STM32_Programmer_CLI.exe not found"; exit 1 }

& $cli.FullName -c port=SWD mode=UR -w $elf -v -rst
