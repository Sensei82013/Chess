# Places and autoroutes the NFC 2x2 test board on a working copy.
#   -Rebase   first redraw outline, silkscreen, coils and holes from nfc_geom.py
#             (needed after a size change). This removes ALL existing tracks.
#   -Apply    replace the real board with the result, after making a backup.
# Without -Apply nothing in the project changes except the routing-work folder.
# Close the board in KiCad first. Needs tools\vendor (portable Java + Freerouting).
param([int]$Passes = 25, [switch]$Rebase, [switch]$Apply)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$proj = Join-Path $root "PCBs\test boards\NFC Test 2x2"
$board = Join-Path $proj "NFC Test 2x2.kicad_pcb"
if (Test-Path (Join-Path $proj "~NFC Test 2x2.kicad_pcb.lck")) { Write-Error "The board is open in KiCad. Close it first."; exit 1 }
$env:FONTCONFIG_FILE = Join-Path $here "fonts.conf"
$py = "C:\Program Files\KiCad\9.0\bin\python.exe"
$java = (Get-ChildItem (Join-Path $here "vendor") -Filter "jdk-*" -Directory | Select-Object -First 1).FullName + "\bin\java.exe"
$jar = (Get-ChildItem (Join-Path $here "vendor") -Filter "freerouting-*.jar" | Select-Object -First 1).FullName
$quiet = { "$_" -notmatch "duplicate image handler|memory leak" }
$work = Join-Path $proj "routing-work"
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item $board "$work\in.kicad_pcb" -Force
foreach ($n in "rebased", "placed", "prepped", "routed") { Copy-Item (Join-Path $proj "NFC Test 2x2.kicad_pro") "$work\$n.kicad_pro" -Force }
Copy-Item (Join-Path $proj "fp-lib-table"), (Join-Path $proj "sym-lib-table") $work -Force
$start = "$work\in.kicad_pcb"
if ($Rebase) {
    & $py (Join-Path $here "make_nfc_test.py") $root --rebase "$work\in.kicad_pcb" "$work\rebased.kicad_pcb" 2>&1 | Where-Object $quiet
    $start = "$work\rebased.kicad_pcb"
}
& $py (Join-Path $here "place_nfc_test.py") $start "$work\placed.kicad_pcb" 2>&1 | Where-Object $quiet
& $py (Join-Path $here "route_nfc_test.py") prep "$work\placed.kicad_pcb" "$work\prepped.kicad_pcb" "$work\board.dsn" 2>&1 | Where-Object $quiet
Remove-Item "$work\board.ses" -ErrorAction SilentlyContinue
# The optimizer is switched off: it can run for an hour and gains little here.
& $java "-Djava.awt.headless=true" -jar $jar "--gui.enabled=false" "--router.optimizer.enabled=false" -de "$work\board.dsn" -do "$work\board.ses" -mp $Passes *> "$work\freerouting.log"
if (-not (Test-Path "$work\board.ses")) { Write-Error "Freerouting wrote no result. See $work\freerouting.log"; exit 1 }
& $py (Join-Path $here "route_nfc_test.py") finish "$work\prepped.kicad_pcb" "$work\board.ses" "$work\routed.kicad_pcb" 2>&1 | Where-Object $quiet
& $py (Join-Path $here "route_nfc_test.py") clean "$work\routed.kicad_pcb" 2>&1 | Where-Object $quiet
"Routed copy: $work\routed.kicad_pcb  (check it with kicad-cli pcb drc --schematic-parity)"
if ($Apply) {
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    Copy-Item $board (Join-Path $proj "NFC Test 2x2.before-routing-$stamp.kicad_pcb")
    Copy-Item "$work\routed.kicad_pcb" $board -Force
    "Board replaced. Backup: NFC Test 2x2.before-routing-$stamp.kicad_pcb"
}
