# Sends the built firmware to the board over Wi-Fi (no USB needed).
#   .\ota.ps1                    board on its own network (join ChessBoard-XXXX, password chessboard)
#   .\ota.ps1 -Board 192.168.1.42   board on the home network (address shown on the dashboard)
#   -Build                       build first
param([string]$Board = "192.168.4.1", [switch]$Build)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($Build) { & (Join-Path $here "build.ps1"); if ($LASTEXITCODE) { exit $LASTEXITCODE } }
$bin = Join-Path $env:USERPROFILE "esp\chessboard-build\chessboard.bin"
if (-not (Test-Path $bin)) { Write-Error "no $bin: run .\build.ps1 first" }
$size = (Get-Item $bin).Length
Write-Host "sending $([math]::Round($size / 1024)) KB to http://$Board/api/ota ..."
try {
    $r = Invoke-WebRequest -Uri "http://$Board/api/ota" -Method Post -InFile $bin `
        -ContentType "application/octet-stream" -TimeoutSec 120 -UseBasicParsing
    Write-Host $r.Content.Trim()
} catch {
    Write-Error "update failed: $($_.Exception.Message)"
}
Write-Host "the board restarts; the dashboard is back at http://$Board/ in a few seconds"
