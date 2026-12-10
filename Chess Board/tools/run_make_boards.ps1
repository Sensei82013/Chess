# Regenerates the tile boards + overview. Pass -Force to overwrite boards that
# already contain footprints/tracks/zones.
param([switch]$Force, [switch]$SilkOnly, [switch]$Notches, [switch]$CoilLabels)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$args = @((Join-Path $here "make_boards.py"), (Split-Path -Parent $here))
if ($Force) { $args += "--force" }
$f = { "$_" -notmatch "duplicate image handler|swig/python" }
if ($CoilLabels) {   # existing tiles: add the square names inside the coils, back silk only (backups made)
    & $py @($args + "--coil-labels") 2>&1 | Where-Object $f
} elseif ($Notches) {   # existing (hand-routed) tiles: redraw only the Edge.Cuts outline (backups made), refill pours
    & $py @($args + "--notches") 2>&1 | Where-Object $f
} elseif ($SilkOnly) {   # existing (hand-routed) tiles: strip, then redraw the front silkscreen, one process each
    foreach ($t in "A5-D8","E5-H8","A1-D4","E1-H4") {   # removing breaks the process: one per tile
        $env:TILE_ONLY = $t
        & $py @($args + "--silk-strip") 2>&1 | Where-Object $f
    }
    Remove-Item Env:TILE_ONLY
    & $py @($args + "--silk-add") 2>&1 | Where-Object $f
} else { & $py @args 2>&1 | Where-Object $f }
