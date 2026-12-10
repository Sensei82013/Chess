# Writes the four reader tiles' schematics (root + 16 reader sheets each).
# -Force overwrites sheets that have been saved in KiCad since.
param([switch]$Force)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$args = @((Join-Path $here "make_tile_sch.py"), (Split-Path -Parent $here))
if ($Force) { $args += "--force" }
& python @args
