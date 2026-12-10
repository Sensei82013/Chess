# Puts the staged tile boards and root schematics (PCBs/product/_staging/, made by
# update_tiles_link.py and make_tile_sch.py --tiles-dir) into PCBs/product/, after a backup.
# Refuses while KiCad has a tile open (unless -IgnoreOpen: then don't save that tile from the
# open KiCad afterwards, or it overwrites the swap), or if a real tile changed after it was staged.
param([switch]$IgnoreOpen)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$product = Join-Path $root "PCBs\product"
$stage = Join-Path $product "_staging"
$cli = "C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$tiles = "A1-D4", "E1-H4", "A5-D8", "E5-H8"
foreach ($t in $tiles) {
    $real = Join-Path $product "Tile $t"
    if (-not $IgnoreOpen -and (Get-ChildItem $real -Filter "*.lck" -ErrorAction SilentlyContinue)) { Write-Error "Tile $t is open in KiCad. Close KiCad first."; exit 1 }
    $rp = Get-Item (Join-Path $real "Tile $t.kicad_pcb")
    $sp = Get-Item (Join-Path $stage "Tile $t\Tile $t.kicad_pcb")
    if ($rp.LastWriteTime -gt $sp.LastWriteTime) { Write-Error "Tile $t was saved after it was staged. Re-stage it (update_tiles_link.py strip/add) first."; exit 1 }
}
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
foreach ($t in $tiles) {
    $real = Join-Path $product "Tile $t"
    foreach ($ext in "kicad_pcb", "kicad_sch") {
        Copy-Item (Join-Path $real "Tile $t.$ext") (Join-Path $real "Tile $t.before-link-$stamp.$ext")
        Copy-Item (Join-Path $stage "Tile $t\Tile $t.$ext") (Join-Path $real "Tile $t.$ext") -Force
    }
    & $cli sch export pdf -o (Join-Path $real "Tile $t-schematic.pdf") (Join-Path $real "Tile $t.kicad_sch") | Out-Null
    & $cli pcb render --side bottom -w 1600 -h 1600 -o (Join-Path $real "Tile $t-bottom.png") (Join-Path $real "Tile $t.kicad_pcb") | Select-Object -Last 1
    "Tile ${t}: replaced (backups *.before-link-$stamp.*)"
}
