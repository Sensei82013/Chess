"""Preview renders of the hub concept sketch (normal Python 3 + numpy + matplotlib).

    python render_hub_sketch.py "<...>\\Chess Board\\CAD\\Concepts\\Hub link"

Reuses render_base.py's z-buffer renderer on the meshes make_hub_sketch.py writes
to _build/hub/.
"""
import os, sys
D = sys.argv[1]
sys.argv = [sys.argv[0], D]                 # render_base reads its folder from argv at import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_base as R                     # noqa: E402

import paths                                # noqa: E402
PRE = paths.HUB_PREVIEW                     # coarse meshes from make_hub_sketch.py (_build/hub)
COL = {"inner_support": (0.30, 0.29, 0.29), "hub_pcb": (0.10, 0.35, 0.15), "spring_headers": (0.85, 0.70, 0.25),
       "magnets": (0.75, 0.75, 0.80), "tile_pads": (0.95, 0.80, 0.30), "tile_discs": (0.45, 0.50, 0.60),
       "tile_parts_ref": (0.80, 0.35, 0.25), "tiles": (0.12, 0.12, 0.13)}


def scene(names, light=(-0.45, -0.75, 0.9), lift=0.0):
    polys, cols = [], []
    for n in names:
        t = R.read_stl(os.path.join(PRE, f"{n}.stl"))
        if lift and n in ("tiles", "tile_pads", "tile_discs", "tile_parts_ref"):
            t = t + [0, 0, lift]
        polys += list(t)
        cols += list(R.shade(t, COL[n], light))
    return polys, cols


under = ["inner_support", "hub_pcb", "spring_headers", "magnets"]
p, c = scene(under + ["tile_parts_ref", "tile_discs", "tile_pads"])
R.render(os.path.join(D, "preview-support-iso.png"), 32, -60, p, c)
R.render(os.path.join(D, "preview-support-plan.png"), 89.9, -90, p, c)
p, c = scene(under + ["tile_discs", "tile_pads"], lift=12)
R.render(os.path.join(D, "preview-hub-closeup.png"), 38, -55, p, c, center=(224, 224, 48), span=70)
p, c = scene(under + ["tiles", "tile_discs", "tile_pads"], light=(-0.45, -0.75, -0.9))
R.render(os.path.join(D, "preview-underside.png"), -40, -60, p, c)
