# Programs build\piece.elf over SWD with STM32CubeProgrammer's CLI
# (the copy inside STM32CubeIDE), verifies it and resets the chip.
# The piece runs from its supercapacitor: charge it first, or feed 2.5 V (never 3.3 V: the capacitor is a 2.7 V part).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$elf = Join-Path $here "build\piece.elf"
if (-not (Test-Path $elf)) { Write-Error "Run build.ps1 first"; exit 1 }

$cli = @(
    Get-ChildItem "C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe" -ErrorAction SilentlyContinue
    Get-ChildItem "C:\ST" -Directory -Filter "STM32CubeIDE_*" -ErrorAction SilentlyContinue |
        ForEach-Object { Get-ChildItem (Join-Path $_.FullName "STM32CubeIDE\plugins") -Directory -Filter "*cubeprogrammer*" } |
        Sort-Object Name -Descending |
        ForEach-Object { Get-Item (Join-Path $_.FullName "tools\bin\STM32_Programmer_CLI.exe") -ErrorAction SilentlyContinue }
) | Select-Object -First 1
if (-not $cli) { Write-Error "STM32_Programmer_CLI.exe not found"; exit 1 }

# A factory-new STM32G0 keeps starting its boot loader after the first programming until power is lost or its "empty"
# flag (FLASH_ACR bit 16) is cleared. The capacitor never loses power on its own, so clear it here (0x00040600 = the
# register's reset value without that bit).
& $cli.FullName -c port=SWD mode=UR -w $elf -v -w32 0x40022000 0x00040600 -rst
