"""refill.py CONFIG : fill every pour of the joined board and save it (KiCad's Python)."""
import sys, os, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
config = sys.argv[1]
p = os.path.normpath(os.path.join(HERE, "..", "..", "PCBs", "concepts", config, f"{config}.kicad_pcb"))
b = pcbnew.LoadBoard(p)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(p, b)
e = b.GetBoardEdgesBoundingBox()
print(config, "filled", len(list(b.Zones())), "zones; edge box mm", round(pcbnew.ToMM(e.GetWidth()), 2), "x", round(pcbnew.ToMM(e.GetHeight()), 2))
