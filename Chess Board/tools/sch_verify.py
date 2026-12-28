"""sch_verify.py NEWDIR BASE_NET BASE_ERC.json [ROOT.kicad_sch] -- prove a schematic re-layout changed no electrical fact.
Exports the netlist of NEWDIR's root sheet (ROOT, default: the .kicad_sch named like the folder's .kicad_pro) and compares
with the baseline (a netlist exported from the old sheets with `kicad-cli sch export netlist --format kicadsexpr`): every
(ref, pin) -> net name, every component's value/footprint/tstamp/sheetpath/fields; ERC violation counts by type must not
grow (take the baseline ERC from the old sheets in the SAME kind of folder: project lib tables must resolve, so the
folder has to sit two levels below PCBs/).  Generic: copy in KiCad/tools/."""
import sys, os, json, subprocess, collections
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\KiCad\tools")
from sexp import parse, find, get, unq
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def load(p):
    r = parse(open(p, encoding="utf-8").read())
    comps = {}
    for c in find(get(r, "components"), "comp"):
        ref = unq(get(c, "ref")[1])
        fields = {unq(get(f, "name")[1]): (unq(f[2]) if len(f) > 2 else "") for f in find(get(c, "fields"), "field")} if get(c, "fields") else {}
        sp = get(c, "sheetpath")
        comps[ref] = (unq(get(c, "value")[1]) if get(c, "value") else "", unq(get(c, "footprint")[1]) if get(c, "footprint") else "",
                      unq(get(c, "tstamps")[1]) if get(c, "tstamps") else "", unq(get(sp, "names")[1]) if sp else "", tuple(sorted(fields.items())))
    pins = {}
    for n in find(get(r, "nets"), "net"):
        name = unq(get(n, "name")[1])
        for nd in find(n, "node"):
            pins[(unq(get(nd, "ref")[1]), unq(get(nd, "pin")[1]))] = name
    return comps, pins


def root_of(d, name=None):
    if name: return os.path.join(d, name)
    pro = [f for f in os.listdir(d) if f.endswith(".kicad_pro")]
    return os.path.join(d, os.path.splitext(pro[0])[0] + ".kicad_sch") if pro else os.path.join(d, "Tile A1-D4.kicad_sch")


def main(newdir, base_net, base_erc, root_name=None):
    root = root_of(newdir, root_name)
    net = os.path.join(newdir, "new.net"); erc = os.path.join(newdir, "erc_new.json")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net, root], check=True, capture_output=True)
    subprocess.run([CLI, "sch", "erc", "--severity-all", "--format", "json", "-o", erc, root], check=True, capture_output=True)
    ca, pa = load(base_net); cb, pb = load(net)
    bad = 0
    for k in sorted(set(pa) | set(pb)):
        if pa.get(k) != pb.get(k):
            print("PIN", k, pa.get(k), "->", pb.get(k)); bad += 1
    for r in sorted(set(ca) | set(cb)):
        if ca.get(r) != cb.get(r):
            print("COMP", r, ca.get(r), "->", cb.get(r)); bad += 1
    def cnt(p):
        d = json.load(open(p)); c = collections.Counter()
        for s in d["sheets"]:
            for v in s["violations"]: c[(v["severity"], v["type"])] += 1
        return c
    ea, eb = cnt(base_erc), cnt(erc)
    print("netlist: %d pins, %d components, %d differences" % (len(pb), len(cb), bad))
    print("ERC base:", dict(ea)); print("ERC new :", dict(eb))
    worse = {k: (ea.get(k, 0), v) for k, v in eb.items() if v > ea.get(k, 0)}
    if worse: print("ERC WORSE:", worse)
    return bad == 0 and not worse


if __name__ == "__main__":
    sys.exit(0 if main(*sys.argv[1:5]) else 1)
