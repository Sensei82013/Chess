"""Project files of the piece boards: library tables, JLC-safe rules and net classes (KiCad resets them on a scripted save)."""
import json, os, shutil
import paths

POWER = {"VCAP": 0.4, "VMOT": 0.4, "GND": 0.3}
MOTOR = ["/%s%s" % (a, b) for a in "LR" for b in ("A+", "A-", "B+", "B-")] + ["/CHG_A", "/CHG_B", "/CH_1"]


def project(name):
    d = os.path.join(paths.PRODUCT, name)
    os.makedirs(d, exist_ok=True)
    for f in ("fp-lib-table", "sym-lib-table"):
        shutil.copy(os.path.join(paths.POST, f), d)
    j = json.load(open(os.path.join(paths.POST, "Link Post.kicad_pro"), encoding="utf-8"))
    j["meta"]["filename"] = name + ".kicad_pro"
    base = j["net_settings"]["classes"][0]
    base.update(clearance=0.13, track_width=0.13 if name == "Piece Coil" else 0.15, via_diameter=0.5, via_drill=0.3)
    cl = [dict(base, name=n, track_width=w, clearance=0.15, priority=k) for k, (n, w) in enumerate((("Power", 0.4), ("Switch", 0.4), ("Motor", 0.25)))]
    j["net_settings"]["classes"] = [base] + cl
    j["net_settings"]["netclass_patterns"] = [{"netclass": "Power", "pattern": n} for n in POWER] + [{"netclass": "Motor", "pattern": n} for n in MOTOR] + \
        [{"netclass": "Switch", "pattern": "*U2-SW*"}]
    j["board"]["design_settings"]["rules"].update(min_copper_edge_clearance=0.25, min_via_diameter=0.5, min_through_hole_diameter=0.3, min_track_width=0.12,
                                                  min_clearance=0.12, min_via_annular_width=0.1, min_hole_clearance=0.2, min_hole_to_hole=0.25)
    if name == "Piece Coil":                                 # one-part nets: a label there always looks dangling
        j.setdefault("erc", {}).setdefault("rule_severities", {})["label_dangling"] = "ignore"
    json.dump(j, open(os.path.join(d, name + ".kicad_pro"), "w", encoding="utf-8", newline="\n"), indent=2)
