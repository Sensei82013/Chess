"""KiCad 3D renders of the four tiles, for drawing the real board in the CAD previews.

    python render_tiles.py            # refresh whatever is out of date
    python render_tiles.py --force

Writes _build/tiles/<tile>-top.png and -bottom.png (orthographic, transparent, cropped to
the tile). A render older than its .kicad_pcb is made again, so previews always show the
board as it is now (user, 2026-12-18: "use the latest board renders from kicad when
modeling"). Read-only on the boards.
"""
import os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
OUT = os.path.join(paths.BUILD, "tiles")
TILE, PX = 224.0, 2000
ORIGIN = {"A1-D4": (0.0, 0.0), "E1-H4": (TILE, 0.0), "A5-D8": (0.0, TILE), "E5-H8": (TILE, TILE)}


def tile_png(tile, side, force=False):
    pcb = os.path.join(paths.tile_dir(tile), f"Tile {tile}.kicad_pcb")
    out = os.path.join(OUT, f"{tile}-{side}.png")
    if force or not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(pcb):
        os.makedirs(OUT, exist_ok=True)
        subprocess.run([CLI, "pcb", "render", "--width", str(PX), "--height", str(PX), "--side", side,
                        "--background", "transparent", "--output", out, pcb], check=True, stdout=subprocess.DEVNULL)
        im = Image.open(out).convert("RGBA")
        im.crop(im.getchannel("A").point(lambda a: 255 if a > 127 else 0).getbbox()).save(out)
        print("rendered", out, flush=True)
    return out


def board_texture(side, px=1800, tiles=None):
    """The assembled board as a float RGBA array, row 0 at y = 0 (south), column 0 at x = 0
    (west) whichever side is drawn. tiles: only these (the others stay transparent)."""
    tex = np.zeros((2 * px, 2 * px, 4))
    for t, (ox, oy) in ORIGIN.items():
        if tiles is not None and t not in tiles:
            continue
        im = np.asarray(Image.open(tile_png(t, side)).convert("RGBA").resize((px, px), Image.LANCZOS), float) / 255
        im = im[::-1]                                  # image rows go down, y goes up
        if side == "bottom":
            im = im[:, ::-1]                           # seen from below, x is mirrored
        c, r = int(ox / TILE) * px, int(oy / TILE) * px
        tex[r:r + px, c:c + px] = im
    return tex


if __name__ == "__main__":
    for t in ORIGIN:
        for s in ("top", "bottom"):
            tile_png(t, s, "--force" in sys.argv)
