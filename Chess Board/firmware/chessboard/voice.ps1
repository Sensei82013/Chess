# Sends the voice pack (voice\voice.bin, from tools\voice\make_voice_pack.py) to the
# board over Wi-Fi. It goes into the flash partition "storage"; the firmware is untouched.
#   .\voice.ps1                     board on its own network (join CHESSBOARD, password chessboard)
#   .\voice.ps1 -Board 192.168.1.42 board on the home network
# Over USB instead:  python -m esptool --chip esp32s3 write_flash 0x420000 voice\voice.bin
param([string]$Board = "192.168.4.1", [string]$Pack = "")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Pack) { $Pack = Join-Path $here "voice\voice.bin" }
if (-not (Test-Path $Pack)) { Write-Error "no ${Pack}: run tools\voice\make_voice_pack.py first" }
$size = (Get-Item $Pack).Length
Write-Host "sending $([math]::Round($size / 1MB, 1)) MB to http://$Board/api/voice (about a minute) ..."
try {
    $r = Invoke-WebRequest -Uri "http://$Board/api/voice" -Method Post -InFile $Pack `
        -ContentType "application/octet-stream" -TimeoutSec 600 -UseBasicParsing
    Write-Host $r.Content.Trim()
} catch {
    Write-Error "voice upload failed: $($_.Exception.Message)"
}
