# Regenerates the NFC 2x2 test board and its schematic (both from nfc_netlist.py). Pass -Force to overwrite a board that
# contains footprints the script didn't create.
param([switch]$Force)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$args = @((Join-Path $here "make_nfc_test.py"), (Split-Path -Parent $here))
if ($Force) { $args += "--force" }
& $py @args 2>&1 | Where-Object { "$_" -notmatch "duplicate image handler" }
$sch = @((Join-Path $here "make_nfc_sch.py"), (Split-Path -Parent $here))
if ($Force) { $sch += "--force" }
& $py @sch
