"""Small finned heatsink for the king's STM32 (LQFP-32 7x7): 9 x 9 mm base on top of the chip (chip
top at 1.6 mm), 6 fins up to 12 mm above the PCB (the king's 12 mm component height, AGENTS.md).
An aesthetic stand-in, not a catalogue part.  Run with FreeCAD 0.21's python:
    python make_chip_heatsink.py "<...>\Chess Board"
Writes PCBs/lib/ChessBoard.3dshapes/STM32-heatsink-9x9.step (z = 0 at the PCB top, centred on x, y)."""
import os, sys
import FreeCAD, Part
V = FreeCAD.Vector
root = os.path.abspath(sys.argv[1])
z_chip, base_t, top = 1.6, 1.8, 12.0
shape = Part.makeBox(9.0, 9.0, base_t, V(-4.5, -4.5, z_chip))
n, t = 6, 1.0
pitch = (9.0 - t) / (n - 1)
for i in range(n):
    shape = shape.fuse(Part.makeBox(t, 9.0, top - z_chip - base_t, V(-4.5 + i * pitch, -4.5, z_chip + base_t)))
shape = shape.removeSplitter()
out = os.path.join(root, "PCBs", "lib", "ChessBoard.3dshapes", "STM32-heatsink-9x9.step")
shape.exportStep(out)
print(out, shape.isValid(), round(shape.Volume, 1))
