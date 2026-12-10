# Copies the ChessPieceSync add-in into Fusion's AddIns folder.
# Fusion loads it at the next start (it is set to run on startup), or right away
# from Utilities > Add-Ins (Shift+S) > Add-Ins tab > ChessPieceSync > Run.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $here "fusion\ChessPieceSync"
$dst = Join-Path $env:APPDATA "Autodesk\Autodesk Fusion 360\API\AddIns\ChessPieceSync"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item (Join-Path $src "*") $dst -Force
Write-Host "Installed ChessPieceSync to $dst"
