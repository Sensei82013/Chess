"""verify_merge.py CONFIG : the joined schematic must connect exactly what the tiles' own schematics connect.
Exports the netlist of every tile (read only) and of the joined project, renames each tile pin's net by the
merge rules, and compares (reference, pin) -> net for every pin. Also counts ERC errors."""
import sys, os, subprocess, json, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sx, merge_config as M
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
config = sys.argv[1]
tiles = M.CONFIGS[config]
tmp = tempfile.mkdtemp()
def netlist(sch, out):
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch], check=True, capture_output=True)
    d = sx.parse(open(out, encoding="utf-8").read())
    nets = sx.find1(d, "nets")
    pins = {}
    for n in sx.find(nets, "net"):
        name = str(sx.find1(n, "name")[1])
        for nd in sx.find(n, "node"):
            pins[(str(sx.find1(nd, "ref")[1]), str(sx.find1(nd, "pin")[1]))] = name
    comps = {}
    for c in sx.find(sx.find1(d, "components"), "comp"):
        ref = str(sx.find1(c, "ref")[1])
        comps[ref] = (str(sx.find1(c, "value")[1]), str((sx.find1(c, "footprint") or ["", ""])[1]), str((sx.find1(c, "tstamps") or ["", ""])[1]))
    return pins, comps
parsed = {t: sx.parse(open(os.path.join(M.tile_dir(t), f"Tile {t}.kicad_pcb"), encoding="utf-8").read()) for t in M.TILES}
plan = M.Plan(parsed)
merged, mcomps = netlist(os.path.join(M.CONCEPTS, config, f"{config}.kicad_sch"), os.path.join(tmp, "m.net"))
bad = 0; total = 0; seen = set()
for t in tiles:
    _, _, off, tag = M.TILES[t]
    pins, comps = netlist(os.path.join(M.tile_dir(t), f"Tile {t}.kicad_sch"), os.path.join(tmp, t + ".net"))
    for (ref, pin), name in pins.items():
        total += 1
        k = (M.rr(ref, off), pin)
        seen.add(k)
        want = plan.net(name, t)
        got = merged.get(k)
        if got != want:
            bad += 1
            if bad <= 12:
                print("DIFF", t, ref, pin, "tile:", name, "want:", want, "got:", got)
    for ref, v in comps.items():
        k = M.rr(ref, off)
        if k not in mcomps or mcomps[k][:2] != v[:2]:
            bad += 1
            if bad <= 12: print("COMP DIFF", t, ref, v[:2], mcomps.get(k, ("missing",))[:2])
extra = [k for k in merged if k not in seen]
print(f"{config}: {total} tile pins checked, {bad} differences, {len(extra)} extra pins in the joined netlist, "
      f"{len(mcomps)} components")
r = subprocess.run([CLI, "sch", "erc", "--severity-all", "--format", "json", "-o", os.path.join(tmp, "erc.json"),
                    os.path.join(M.CONCEPTS, config, f"{config}.kicad_sch")], capture_output=True, text=True)
e = json.load(open(os.path.join(tmp, "erc.json"), encoding="utf-8"))
import collections
cnt = collections.Counter((v["severity"], v["type"]) for s in e["sheets"] for v in s["violations"])
print("ERC:", dict(cnt))
