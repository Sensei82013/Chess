# Puts the NFC readers (copied from square A2 of the NFC 2x2 test board) on the
# four tile boards. Run run_make_boards.ps1 -Force first: this script refuses a
# tile that already has layout on it.
# -Out <folder> writes copies there instead of into tiles/.
param([string]$Out)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$args = @((Join-Path $here "make_reader_tiles.py"), (Split-Path -Parent $here))
if ($Out) { $args += @("--out", $Out) }
& $py @args 2>&1 | Where-Object { "$_" -notmatch "duplicate image handler" }
