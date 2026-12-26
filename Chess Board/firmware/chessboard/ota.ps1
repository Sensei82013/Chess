# Sends the built firmware to the board over Wi-Fi (no USB needed).
#   .\ota.ps1                       finds the board: chessboard.local (v1.8.6 and later), else
#                                   asks it over USB for its address if it's plugged into this
#                                   computer, else its own network (join CHESSBOARD, password
#                                   chessboard)
#   .\ota.ps1 -Board 192.168.1.42   that address first; if nothing answers there it looks for
#                                   the board as above
#   -Find                           only print where the board is
#   -Build                          build first
#
# The home router hands out addresses, and after a router restart the board can come
# back at a new one (Tile 1, 2026-12-24: 192.168.1.28 became .10). The name doesn't change.
param([string]$Board = "", [switch]$Build, [switch]$Find)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Test-Board([string]$ip) {
    try {
        $r = Invoke-WebRequest -Uri "http://$ip/api/state" -TimeoutSec 4 -UseBasicParsing
        return $r.Content -match '"fw"'
    } catch { return $false }
}

# Asks the board's console (the ESP32's own USB, VID 303A PID 1001) for its home address.
function Get-UsbAddress {
    $dev = Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -match 'VID_303A&PID_1001' -and $_.FriendlyName -match '\((COM\d+)\)' } |
        Select-Object -First 1
    if (-not $dev) { return $null }
    $null = $dev.FriendlyName -match '\((COM\d+)\)'
    $port = New-Object System.IO.Ports.SerialPort $matches[1], 115200
    $port.DtrEnable = $false     # DTR and RTS left released: opening the port doesn't reset the board
    $port.RtsEnable = $false
    try { $port.Open() } catch { Write-Host "  $($matches[1]) is busy (a monitor open?)"; return $null }
    try {
        $port.DiscardInBuffer()
        $port.Write("wifi`r`n")
        $out = ""
        $end = (Get-Date).AddSeconds(3)
        while ((Get-Date) -lt $end) {
            Start-Sleep -Milliseconds 100
            $out += $port.ReadExisting()
            if ($out -match 'home network .+ at (\d+\.\d+\.\d+\.\d+)') { return $matches[1] }
            if ($out -match 'home network none') { return $null }
        }
    } finally { $port.Close() }
    return $null
}

function Find-Board([string]$first) {
    if ($first) {
        if (Test-Board $first) { return $first }
        Write-Host "no answer at $first; looking for the board"
    }
    if (Test-Board "chessboard.local") { return "chessboard.local" }
    $ip = Get-UsbAddress
    if ($ip) {
        Write-Host "  over USB it says it is at $ip"
        if (Test-Board $ip) { return $ip }
    }
    if (Test-Board "192.168.4.1") { return "192.168.4.1" }
    return $null
}

$addr = Find-Board $Board
if (-not $addr) {
    Write-Error ("board not found: not over USB, not on its own network. Join CHESSBOARD " +
                 "(password chessboard) or plug it into this computer, then try again")
}
if ($Find) { Write-Host "the board is at http://$addr/"; exit 0 }

if ($Build) { & (Join-Path $here "build.ps1"); if ($LASTEXITCODE) { exit $LASTEXITCODE } }
$name = if ($here -match "\\worktrees\\([^\\]+)\\") { "chessboard-" + $Matches[1] } else { "chessboard" }   # as build.ps1
$bin = Join-Path $env:USERPROFILE "esp\$name-build\chessboard.bin"
if (-not (Test-Path $bin)) { Write-Error "no ${bin}: run .\build.ps1 first" }
$size = (Get-Item $bin).Length
Write-Host "sending $([math]::Round($size / 1024)) KB to http://$addr/api/ota ..."
try {
    $r = Invoke-WebRequest -Uri "http://$addr/api/ota" -Method Post -InFile $bin `
        -ContentType "application/octet-stream" -TimeoutSec 120 -UseBasicParsing
    Write-Host $r.Content.Trim()
} catch {
    Write-Error "update failed: $($_.Exception.Message)"
}
Write-Host "the board restarts; the dashboard is back at http://$addr/ in a few seconds"
