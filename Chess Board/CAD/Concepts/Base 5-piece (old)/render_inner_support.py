"""Preview renders of the inner support (normal Python 3 + numpy/matplotlib).

    python render_inner_support.py

Reads the meshes make_inner_support.py writes to _build/inner_support/ and the
base meshes in _build/board/, writes preview-*.png to CAD/Board/Inner Support/.
"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import paths
sys.argv = [sys.argv[0], paths.CAD_BOARD]
import render_base as R

PRE = os.path.join(paths.BUILD, "inner_support")
OUT = os.path.join(paths.CAD_BOARD, "Inner Support")
PAL = {"support_SW": (0.75, 0.45, 0.30), "support_SE": (0.40, 0.55, 0.75), "support_NE": (0.55, 0.70, 0.45),
       "support_NW": (0.80, 0.70, 0.35), "support_centre": (0.65, 0.45, 0.70), "linkpost": (0.15, 0.35, 0.20)}


def scene(with_base=True, base_rgb=(0.30, 0.29, 0.29), skip=()):
    polys, cols = [], []
    if with_base:
        for f in sorted(glob.glob(os.path.join(paths.BOARD_PREVIEW, "quad_*.stl"))):
            t = R.read_stl(f)
            polys += list(t); cols += list(R.shade(t, base_rgb))
    for f in sorted(glob.glob(os.path.join(PRE, "*.stl"))):
        name = os.path.basename(f)[:-4]
        if name in skip:
            continue
        t = R.read_stl(f)
        polys += list(t); cols += list(R.shade(t, PAL.get(name, (0.6, 0.6, 0.6))))
    return polys, cols


if __name__ == "__main__":
    p, c = scene()
    R.render(os.path.join(OUT, "preview-in-base.png"), 50, -60, p, c)
    p2, c2 = scene(with_base=False)
    R.render(os.path.join(OUT, "preview-post.png"), 30, -60, p2, c2, center=(224, 224, 40), span=70)
    R.render(os.path.join(OUT, "preview-hook.png"), 10, -90, p2, c2, center=(240, 224, 40), span=30)
    p3, c3 = scene(with_base=False, skip=("linkpost",))
    R.render(os.path.join(OUT, "preview-post-reliefs.png"), 45, -60, p3, c3, center=(224, 224, 44), span=45)
    R.render(os.path.join(OUT, "preview-post-cavity.png"), -45, -60, p3, c3, center=(224, 224, 20), span=60)
    R.render(os.path.join(OUT, "preview-junction.png"), 40, -60, p, c, center=(224, 124, 10), span=60)
