"""Add the pogo strip's 3D models to every pogo footprint already on a board.

    python add_pogo_models.py <in.kicad_pcb> <out.kicad_pcb>

The board keeps its own copy of each footprint, so a model added to the library
footprint doesn't reach a routed board by itself. This copies the two model
entries of the library footprint (free height shown, working height hidden)
onto each PogoPin_Xinyangze_YZ85915058P footprint on the board. Nothing else
changes. Run on a copy; replace the board only with KiCad closed.
"""
import sys, pcbnew
NAME = "PogoPin_Xinyangze_YZ85915058P_1x04_P2.54mm"
PATH = "${KIPRJMOD}/../../lib/ChessBoard.3dshapes/YZ85915058P-04025-02"
b = pcbnew.LoadBoard(sys.argv[1])
n = 0
for f in b.GetFootprints():
    if str(f.GetFPID().GetLibItemName()) != NAME:
        continue
    f.Models().clear()
    for sfx, show in (("", True), ("_working", False)):
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = PATH + sfx + ".step"
        m.m_Offset = pcbnew.VECTOR3D(0, 0, 0.5)
        m.m_Show = show
        f.Models().push_back(m)
    n += 1
b.Save(sys.argv[2])
print("models added to", n, "pogo footprints")
