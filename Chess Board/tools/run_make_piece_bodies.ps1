# Regenerates the 3D-printable piece bodies (STEP + STL) and their previews.
#   -Styles tech,organic   only rebuild these styles
#   -NoRender              skip the preview renders
#   -NoFusion              don't push the saber parts to Fusion afterwards
# After a saber build it rebuilds saber-set-standard.step and writes
# CAD/_sync/fusion-sync-request.txt; the ChessPieceSync add-in in Fusion
# picks that up and saves the changed parts as new versions of the same designs.
param([string]$Styles = "", [switch]$NoRender, [switch]$NoFusion)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$proj = Split-Path -Parent $here
$fc = "C:\Program Files\FreeCAD 0.21\bin\python.exe"
$args1 = @((Join-Path $here "make_piece_bodies.py"), $proj)
if ($Styles) { $args1 += $Styles }
& $fc @args1
$buildOk = ($LASTEXITCODE -eq 0)
if (-not $NoRender) {
    $args2 = @((Join-Path $here "render_piece_bodies.py"), $proj)
    if ($Styles) { $args2 += $Styles }
    & python @args2
}
$saber = (-not $Styles) -or ($Styles -split "," -contains "saber")
if ($saber -and $buildOk) {
    & $fc (Join-Path $here "make_fusion_set.py") $proj standard
    if (-not $NoFusion) {
        $req = Join-Path $proj "CAD\_sync\fusion-sync-request.txt"
        Set-Content -Path $req -Value (Get-Date -Format s) -Encoding utf8
        Write-Host "Fusion sync requested ($req)"
    }
}
