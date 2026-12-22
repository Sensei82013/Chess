# Regenerates the 3D-printed base (STEP + STL) and its preview renders.
# -NoRender skips the previews (~1.5 min).
param([switch]$NoRender, [switch]$NoFusion)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$proj = Split-Path -Parent $here
& "C:\Program Files\FreeCAD 0.21\bin\python.exe" (Join-Path $here "make_base.py") $proj
if ($LASTEXITCODE -eq 0) {
    & "C:\Program Files\FreeCAD 0.21\bin\python.exe" (Join-Path $here "make_link_guide.py")
}
if (-not $NoRender) {
    & python (Join-Path $here "make_oring_preview.py")
    & python (Join-Path $here "render_base.py") (Join-Path $proj "CAD\Board")
}
# Ask the ChessPieceSync add-in in Fusion to push the changed base parts to the
# "Board" folder (CAD/Board mirrors it) (new versions of the same designs). -NoFusion skips it.
if (-not $NoFusion -and $LASTEXITCODE -eq 0) {
    Set-Content -Path (Join-Path $proj "CAD\_sync\fusion-sync-request.txt") -Value (Get-Date -Format s) -Encoding utf8
}
