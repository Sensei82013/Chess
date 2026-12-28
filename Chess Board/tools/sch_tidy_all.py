"""sch_tidy_all.py SRC_DIR DST_DIR -- redraw every sheet of Tile A1-D4 readably and prove nothing electrical changed.

SRC_DIR holds 'Tile A1-D4.kicad_sch', leds.kicad_sch and reader_*.kicad_sch (the project's lib tables and .kicad_pro must be
beside them for a faithful ERC: run it inside a project folder copy two levels below PCBs/, see KICAD_SKILLS.md).
DST_DIR gets the redrawn sheets (the rest of SRC_DIR is copied over unchanged).  Then:
  netlist of the new sheets == netlist of the old ones (every ref/pin -> net, every component field), ERC counts not worse.
Steps: sch_tidy_reader.py (16 sheets), sch_tidy_leds.py, sch_tidy_root.py, sch_verify.py."""
import sys, os, shutil, subprocess, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def main(src, dst):
    src, dst = os.path.abspath(src), os.path.abspath(dst)
    if src != dst:
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            p = os.path.join(src, f)
            if os.path.isfile(p): shutil.copy2(p, dst)
    root = os.path.join(src, "Tile A1-D4.kicad_sch")
    base_net = os.path.join(dst, "baseline.net"); base_erc = os.path.join(dst, "baseline_erc.json")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", base_net, root], check=True, capture_output=True)
    subprocess.run([CLI, "sch", "erc", "--severity-all", "--format", "json", "-o", base_erc, root], capture_output=True)
    import sch_tidy_reader, sch_tidy_leds, sch_tidy_root
    for f in sorted(glob.glob(os.path.join(src, "reader_*.kicad_sch"))):
        sch_tidy_reader.tidy(f, os.path.join(dst, os.path.basename(f)))
    sch_tidy_leds.tidy(os.path.join(src, "leds.kicad_sch"), os.path.join(dst, "leds.kicad_sch"), base_net)
    sch_tidy_root.tidy(root, os.path.join(dst, "Tile A1-D4.kicad_sch"))
    import sch_verify
    ok = sch_verify.main(dst, base_net, base_erc)
    print("VERIFIED: netlist identical, ERC not worse" if ok else "NOT VERIFIED")
    return ok


if __name__ == "__main__":
    sys.exit(0 if main(*sys.argv[1:3]) else 1)
