# Builds and autoroutes the link post PCB (PCBs/product/Link Post) from the tiles' link pads.
#   -Tiles <folder>  where to read the tiles from (default: PCBs/product; use PCBs/product/_staging before the swap)
#   -Passes <n>      Freerouting passes
#   -PourOnly        don't rebuild: add the GND pour (coil keep-outs, stitching vias) to the
#                    existing board, from a copy, after a backup (*.before-pour-<time>.kicad_pcb)
# Writes PCBs/product/Link Post/Link Post.kicad_pcb (+ schematic). Close it in KiCad first.
param([string]$Tiles = "", [int]$Passes = 20, [switch]$PourOnly)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
if (-not $Tiles) { $Tiles = Join-Path $root "PCBs\product" }
$proj = Join-Path $root "PCBs\product\Link Post"
$board = Join-Path $proj "Link Post.kicad_pcb"
if (Test-Path (Join-Path $proj "~Link Post.kicad_pcb.lck")) { Write-Error "The post board is open in KiCad. Close it first."; exit 1 }
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$java = (Get-ChildItem (Join-Path $here "vendor") -Filter "jdk-*" -Directory | Select-Object -First 1).FullName + "\bin\java.exe"
$jar = (Get-ChildItem (Join-Path $here "vendor") -Filter "freerouting-*.jar" | Select-Object -First 1).FullName
$quiet = { "$_" -notmatch "duplicate image handler|memory leak" }
$work = Join-Path $proj "routing-work"
New-Item -ItemType Directory -Force $work | Out-Null
if ($PourOnly) {
    Copy-Item $board "$work\pour-src.kicad_pcb" -Force
    & $py (Join-Path $here "make_link_post.py") pour "$work\pour-src.kicad_pcb" "$work\poured.kicad_pcb" 2>&1 | Where-Object $quiet
    if (-not (Test-Path "$work\poured.kicad_pcb")) { Write-Error "pour failed"; exit 1 }
    & $py (Join-Path $here "make_link_post.py") pourfill "$work\poured.kicad_pcb" 2>&1 | Where-Object $quiet
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    Copy-Item $board (Join-Path $proj "Link Post.before-pour-$stamp.kicad_pcb")
    Copy-Item "$work\poured.kicad_pcb" $board -Force
    Remove-Item "$work\pour-src.kicad_pcb", "$work\poured.kicad_pcb" -ErrorAction SilentlyContinue
    "Poured: $board (backup Link Post.before-pour-$stamp.kicad_pcb)"
    exit 0
}
& $py (Join-Path $here "make_link_post.py") build $root $Tiles "$work\placed.kicad_pcb" "$work\board.dsn" 2>&1 | Where-Object $quiet
Remove-Item "$work\board.ses" -ErrorAction SilentlyContinue
& $java "-Djava.awt.headless=true" -jar $jar "--gui.enabled=false" "--router.optimizer.enabled=false" -de "$work\board.dsn" -do "$work\board.ses" -mp $Passes *> "$work\freerouting.log"
if (-not (Test-Path "$work\board.ses")) { Write-Error "Freerouting wrote no result. See $work\freerouting.log"; exit 1 }
& $py (Join-Path $here "make_link_post.py") finish "$work\placed.kicad_pcb" "$work\board.ses" "$work\routed.kicad_pcb" 2>&1 | Where-Object $quiet
& $py (Join-Path $here "make_link_post.py") pour "$work\routed.kicad_pcb" $board 2>&1 | Where-Object $quiet
& $py (Join-Path $here "make_link_post.py") pourfill $board 2>&1 | Where-Object $quiet
Copy-Item (Join-Path $proj "Link Post.kicad_pro") (Join-Path $work "placed.kicad_pro") -Force -ErrorAction SilentlyContinue
"Routed: $board"
