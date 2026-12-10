# Imports new STEP/footprint/symbol files from the inboxes into lib/ and
# (re)builds the 12.7 mm piece boards in pieces/. Pass -Force to overwrite
# piece boards that already have tracks/zones/extra footprints, -NoRender to
# skip the 3D preview images.
param([switch]$Force, [switch]$NoRender)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$a = @((Join-Path $here "make_pieces.py"), (Split-Path -Parent $here))
if ($Force) { $a += "--force" }
if ($NoRender) { $a += "--no-render" }
& $py @a 2>&1 | Where-Object { "$_" -notmatch "duplicate image handler" }
