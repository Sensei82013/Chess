# Builds the chess board firmware (ESP32-S3) with ESP-IDF.
#   .\build.ps1                 build
#   .\build.ps1 -Flash          build, then program over the master tile's USB-C
#   .\build.ps1 -Monitor        build, then open the console (Ctrl+] to leave)
#   -Port COM7                  if the port isn't found by itself
param([switch]$Flash, [switch]$Monitor, [string]$Port, [switch]$Clean)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

$idf = if ($env:IDF_PATH) { $env:IDF_PATH } else { Join-Path $env:USERPROFILE "esp\esp-idf" }
if (-not (Test-Path (Join-Path $idf "export.ps1"))) { Write-Error "ESP-IDF not found at $idf (see README.md)"; exit 1 }

# ESP-IDF cannot cope with the space in "Chess Board", so it is reached
# through a junction, and the build output stays outside the project.
# A git worktree gets a junction and build folder of its own, named after it.
$name = "chessboard"
if ($here -match "\\worktrees\\([^\\]+)\\") { $name = "chessboard-" + $Matches[1] }
$work = Join-Path $env:USERPROFILE "esp\$name"
if (-not (Test-Path $work)) { New-Item -ItemType Junction -Path $work -Target $here | Out-Null }
$build = Join-Path $env:USERPROFILE "esp\$name-build"
if ($Clean -and (Test-Path $build)) { Remove-Item -Recurse -Force $build }

# The version label comes from git describe, read only when CMake configures: when it
# would change, touch CMakeLists.txt so the label and its build time stay current.
$desc = Join-Path $build "project_description.json"
if (Test-Path $desc) {
    $was = (Get-Content $desc -Raw | ConvertFrom-Json).project_version
    $now = git -C $here describe --always --tags --dirty 2>$null
    if ($now -and $was -ne $now) { (Get-Item (Join-Path $here "CMakeLists.txt")).LastWriteTime = Get-Date }
}

$ErrorActionPreference = "Continue"
. (Join-Path $idf "export.ps1") | Out-Null

$idfArgs = @("-C", $work, "-B", $build, "-D", "SDKCONFIG=$build\sdkconfig")
if ($Port) { $idfArgs += @("-p", $Port) }
$actions = @("build")
if ($Flash) { $actions += "flash" }
if ($Monitor) { $actions += "monitor" }
idf.py @idfArgs @actions
exit $LASTEXITCODE
