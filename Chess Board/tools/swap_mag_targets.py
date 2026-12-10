"""swap_mag_targets.py strip|add <board in> <board out> <tile> <state.json>

Replace the tile's magnet targets L1-L5 with fresh copies of the footprint tile_netlist gives them
(L_cjiang_FXL0420 since 2026-12-06; was L_Bourns_SRP4020TA), keeping each part's place, side,
rotation, symbol link, field placement and pad nets. Two passes, each in its own process, because
removing footprints breaks KiCad's Python for the rest of a process:
  strip: record L1-L5 into state.json and remove them;
  add:   add the new footprints from state.json.
Refill the pours afterwards in a third process."""
import json, sys, pcbnew
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\tools")
import tile_netlist as T
PRETTY = r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\PCBs\lib\ChessBoard.pretty"
REFS = ("L1", "L2", "L3", "L4", "L5")
mode, src, dst, tile, state = sys.argv[1:6]
b = pcbnew.LoadBoard(src)
fps = {f.GetReference(): f for f in b.GetFootprints()}


def text_state(t):
    return {"x": t.GetPosition().x, "y": t.GetPosition().y, "layer": t.GetLayer(), "visible": t.IsVisible(),
            "w": t.GetTextWidth(), "h": t.GetTextHeight(), "thick": t.GetTextThickness(),
            "mirror": t.IsMirrored(), "angle": t.GetTextAngleDegrees(),
            "hj": int(t.GetHorizJustify()), "vj": int(t.GetVertJustify()), "text": t.GetText()}


def set_text(t, s, keep_text=True):
    t.SetLayer(s["layer"]); t.SetVisible(s["visible"])
    t.SetTextWidth(s["w"]); t.SetTextHeight(s["h"]); t.SetTextThickness(s["thick"])
    t.SetMirrored(s["mirror"]); t.SetTextAngleDegrees(s["angle"])
    t.SetHorizJustify(s["hj"]); t.SetVertJustify(s["vj"])
    t.SetPosition(pcbnew.VECTOR2I(s["x"], s["y"]))


if mode == "strip":
    out = {}
    for ref in REFS:
        f = fps[ref]
        out[ref] = {"fpid": f.GetFPIDAsString(), "x": f.GetPosition().x, "y": f.GetPosition().y,
                    "angle": f.GetOrientationDegrees(), "back": f.GetLayer() == pcbnew.B_Cu,
                    "path": f.GetPath().AsString(), "sheetname": f.GetSheetname(), "sheetfile": f.GetSheetfile(),
                    "locked": f.IsLocked(), "attrs": f.GetAttributes(),
                    "ref": text_state(f.Reference()), "val": text_state(f.Value()),
                    "lcsc": text_state(f.GetFieldByName("LCSC")),
                    "pads": {p.GetNumber(): p.GetNetname() for p in f.Pads()}}
    for ref in REFS:
        b.Remove(fps[ref])
    json.dump(out, open(state, "w"), indent=1)
    b.Save(dst)
    for ref, r in out.items():
        print("stripped", ref, r["fpid"], r["pads"], "back" if r["back"] else "FRONT", r["angle"])
elif mode == "add":
    assert not any(r in fps for r in REFS), "L1-L5 still on the board: run strip first"
    saved = json.load(open(state))
    parts = {p["ref"]: p for p in T.root_parts(*next((c, r) for n, c, r in T.TILES if n == tile))}
    for ref in REFS:
        s, p = saved[ref], parts[ref]
        f = pcbnew.FootprintLoad(PRETTY, p["fp"])                     # fresh load per part (own UUIDs)
        f.SetFPID(pcbnew.LIB_ID("ChessBoard", p["fp"]))
        f.SetReference(ref); f.SetValue(p["val"])
        f.SetPath(pcbnew.KIID_PATH(s["path"]))
        f.SetSheetname(s["sheetname"]); f.SetSheetfile(s["sheetfile"])
        f.SetField("LCSC", p["lcsc"])
        pos = pcbnew.VECTOR2I(s["x"], s["y"])
        f.SetPosition(pos); b.Add(f)
        if s["back"]:
            f.SetLayerAndFlip(pcbnew.B_Cu)
        f.SetPosition(pos); f.SetOrientationDegrees(s["angle"])
        f.SetAttributes(s["attrs"]); f.SetLocked(s["locked"])
        set_text(f.Reference(), s["ref"]); set_text(f.Value(), s["val"]); set_text(f.GetFieldByName("LCSC"), s["lcsc"])
        for pad in f.Pads():
            nn = s["pads"][pad.GetNumber()]
            net = b.FindNet(nn)
            if net is None:
                net = pcbnew.NETINFO_ITEM(b, nn); b.Add(net)
            pad.SetNet(net)
        print("added", ref, p["fp"], p["val"], p["lcsc"],
              [(pd.GetNumber(), pd.GetNetname(), round(pcbnew.ToMM(pd.GetPosition().x), 3),
                round(pcbnew.ToMM(pd.GetPosition().y), 3)) for pd in f.Pads()])
    b.Save(dst)
else:
    raise SystemExit("mode must be strip or add")
print("saved", dst)
