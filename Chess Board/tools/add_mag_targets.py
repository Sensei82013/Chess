"""add_mag_targets.py <board in> <board out> <tile> : add the magnet targets L2-L5 (tile_netlist.MAG_TARGETS) to a tile,
on the bottom, rotation 0, both pads on their own no-connect nets, linked to the root-sheet symbols."""
import sys, pcbnew
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\tools")
import tile_netlist as T
MM = pcbnew.FromMM
PRETTY = r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\PCBs\lib\ChessBoard.pretty"
src, dst, tile = sys.argv[1:4]
b = pcbnew.LoadBoard(src)
refs = {f.GetReference(): f for f in b.GetFootprints()}
assert not any(r in refs for r in ("L2", "L3", "L4", "L5")), "already there"
l1 = refs["L1"]
parts = {p["ref"]: p for p in T.root_parts(*next((c, r) for n, c, r in T.TILES if n == tile))}
for ref, (x, y) in zip(("L2", "L3", "L4", "L5"), T.MAG_TARGETS[tile]):
    p = parts[ref]
    f = pcbnew.FootprintLoad(PRETTY, p["fp"])                 # fresh load per part (own UUIDs)
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", p["fp"]))
    f.SetReference(ref); f.SetValue(p["val"])
    f.SetPath(pcbnew.KIID_PATH(T.fp_path(tile, None, ref)))
    f.SetSheetname(l1.GetSheetname()); f.SetSheetfile(l1.GetSheetfile())
    f.SetField("LCSC", p["lcsc"]); f.GetFieldByName("LCSC").SetVisible(False)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); b.Add(f)
    f.SetLayerAndFlip(pcbnew.B_Cu)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); f.SetOrientationDegrees(0)
    for fl in (f.Reference(), f.Value()): fl.SetLayer(pcbnew.B_Fab)        # like L1: no silk
    f.GetFieldByName("LCSC").SetLayer(pcbnew.B_SilkS)
    for pad in f.Pads():
        nn = T.nc_net(p["sym"], ref, pad.GetNumber())
        net = b.FindNet(nn)
        if net is None:
            net = pcbnew.NETINFO_ITEM(b, nn); b.Add(net)
        pad.SetNet(net)
    print(ref, x, y, [(pd.GetNumber(), pd.GetNetname(), round(pcbnew.ToMM(pd.GetPosition().x), 2), round(pcbnew.ToMM(pd.GetPosition().y), 2)) for pd in f.Pads()])
b.Save(dst)
print("saved", dst)
