# Regenerates the inner support (floor lattice + centre post for the link post PCB)
# into CAD/Board/Inner Support, with preview renders. -NoRender skips the previews.
param([switch]$NoRender, [switch]$NoFusion)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$proj = Split-Path -Parent $here
& "C:\Program Files\FreeCAD 0.21\bin\python.exe" (Join-Path $here "make_inner_support.py") $proj
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not $NoRender) { & python (Join-Path $here "render_inner_support.py") }
# Ask the ChessPieceSync add-in in Fusion to push the new/changed designs
# (CAD/Board/Inner Support mirrors Board > Inner Support). -NoFusion skips it.
if (-not $NoFusion -and $LASTEXITCODE -eq 0) {
    Set-Content -Path (Join-Path $proj "CAD\_sync\fusion-sync-request.txt") -Value (Get-Date -Format s) -Encoding utf8
}
