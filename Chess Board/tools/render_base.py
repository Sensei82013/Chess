"""Preview renders of the 3D-printed base (matplotlib, any normal Python 3).

    python render_base.py "<...>\\Chess Board\\CAD\\Board"

Reads the coarse meshes make_base.py writes to _preview/ (assembled
positions) and writes preview-*.png next to them.
"""
import os, sys, glob, struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

D = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                               # noqa: E402
PRE = paths.BOARD_PREVIEW                  # coarse meshes from make_base.py (_build/board)
SQ, M, FULL, PCB_TOP = 50.0, 24.0, 448.0, 53.6


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:5] == b"solid" and b"facet" in data[:300]:
        v = [list(map(float, l.split()[1:4])) for l in data.decode().splitlines() if l.strip().startswith("vertex")]
        return np.array(v).reshape(-1, 3, 3)
    n = struct.unpack("<I", data[80:84])[0]
    arr = np.frombuffer(data[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return arr["v"].reshape(-1, 3, 3).astype(float)


def shade(tris, rgb, light=(-0.45, -0.75, 0.9), amb=0.32):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    L = np.array(light) / np.linalg.norm(light)
    lam = np.clip(n @ L, 0, 1)
    fill = np.clip(n @ np.array([0.6, 0.3, 0.4]) / np.linalg.norm([0.6, 0.3, 0.4]), 0, 1) * 0.25
    k = amb + 0.75 * lam + fill
    return np.clip(np.outer(k, rgb), 0, 1)


def board_squares():
    quads, cols = [], []
    for i in range(8):
        for j in range(8):
            x0, y0 = M + i * SQ, M + j * SQ
            dark = (i + j) % 2 == 0
            quads.append([[x0, y0, PCB_TOP + 0.05], [x0 + SQ, y0, PCB_TOP + 0.05],
                          [x0 + SQ, y0 + SQ, PCB_TOP + 0.05], [x0, y0 + SQ, PCB_TOP + 0.05]])
            cols.append((0.07, 0.07, 0.08) if dark else (0.86, 0.86, 0.84))
    return quads, cols


def scene(colour_by_piece=False, with_pcb=True, explode=0.0, light=(-0.45, -0.75, 0.9)):
    polys, cols = [], []
    palette = [(0.75, 0.45, 0.30), (0.40, 0.55, 0.75), (0.55, 0.70, 0.45), (0.80, 0.70, 0.35),
               (0.65, 0.45, 0.70), (0.45, 0.70, 0.70), (0.85, 0.55, 0.55), (0.55, 0.55, 0.55),
               (0.70, 0.60, 0.50)]
    for k, f in enumerate(sorted(glob.glob(os.path.join(PRE, "*.stl")))):
        name = os.path.basename(f)[:-4]
        if name == "pcb":
            continue
        t = read_stl(f)
        if explode:
            c = t.reshape(-1, 3).mean(0)
            d = c[:2] - FULL / 2
            t = t + np.array([*(d / (np.linalg.norm(d) + 1e-9) * explode), 0])
        rgb = palette[k % len(palette)] if colour_by_piece else (0.30, 0.29, 0.29)
        polys += list(t)
        cols += list(shade(t, rgb, light))
    if with_pcb:
        t = read_stl(os.path.join(PRE, "pcb.stl"))
        polys += list(t)
        cols += list(shade(t, (0.10, 0.10, 0.11)))
        q, c = board_squares()
        polys += q
        cols += c
    return polys, cols


def render(out, elev, azim, polys, cols, center=None, span=None, size=(1600, 1100), ss=2, **_):
    """Orthographic z-buffer render with flat shading and depth-edge outlines."""
    W, H = size[0] * ss, size[1] * ss
    tris = np.array([np.array(p, float)[:3] for p in polys])
    quads = [np.array(p, float) for p in polys if len(p) == 4]
    cols = np.array(cols, float)[:, :3]
    # split quads (board squares) into a second triangle
    extra_t, extra_c = [], []
    for p, c in zip(polys, cols):
        if len(p) == 4:
            p = np.array(p, float)
            extra_t.append(p[[0, 2, 3]]); extra_c.append(c)
    if extra_t:
        tris = np.concatenate([tris, np.array(extra_t)]); cols = np.concatenate([cols, np.array(extra_c)])
    e, a = np.radians(elev), np.radians(azim)
    fwd = -np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])   # camera looks along fwd
    right = np.cross(fwd, [0, 0, 1.0]); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    P = tris.reshape(-1, 3)
    if center is None:
        center = (P.min(0) + P.max(0)) / 2
    rel = P - np.asarray(center, float)
    u, v, z = rel @ right, rel @ up, rel @ fwd
    if span is None:
        span = max(np.ptp(u) * H / W, np.ptp(v)) * 1.04
    s = H / span
    X = (u * s + W / 2).reshape(-1, 3); Y = (H / 2 - v * s).reshape(-1, 3); Z = z.reshape(-1, 3)
    zbuf = np.full((H, W), np.inf); img = np.ones((H, W, 3))
    for i in range(len(tris)):
        x, y, zz = X[i], Y[i], Z[i]
        x0, x1 = max(int(np.floor(x.min())), 0), min(int(np.ceil(x.max())), W - 1)
        y0, y1 = max(int(np.floor(y.min())), 0), min(int(np.ceil(y.max())), H - 1)
        if x0 > x1 or y0 > y1:
            continue
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
        w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        d = w0 * zz[0] + w1 * zz[1] + w2 * zz[2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        m &= d < sub
        sub[m] = d[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = cols[i]
    # outlines where depth jumps (silhouettes, carved edges)
    fin = np.isfinite(zbuf)
    zb = np.where(fin, zbuf, zbuf[fin].max() + 50 if fin.any() else 0)
    edge = np.zeros((H, W), bool)
    thr = 1.2
    edge[:, 1:] |= np.abs(np.diff(zb, axis=1)) > thr
    edge[1:, :] |= np.abs(np.diff(zb, axis=0)) > thr
    img[edge] *= 0.35
    img = img.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
    plt.imsave(out, np.clip(img, 0, 1))
    print("wrote", out)


if __name__ == "__main__":
    p, c = scene()
    render(os.path.join(D, "preview-iso.png"), 28, -60, p, c)
    # SW corner close-up, low eye level
    render(os.path.join(D, "preview-corner.png"), 12, -60, p, c, center=(60, 40, 28), span=150)
    pp, cc = scene(colour_by_piece=True, with_pcb=False, explode=25)
    render(os.path.join(D, "preview-pieces.png"), 55, -60, pp, cc)
    pu, cu = scene(colour_by_piece=True, with_pcb=False, light=(-0.45, -0.75, -0.9))
    pt, ct = scene(colour_by_piece=True, with_pcb=False)
    render(os.path.join(D, "preview-underside.png"), -50, -60, pu, cu)
    # male tab on the inside of the south wall, for the future inner support
    render(os.path.join(D, "preview-beam-wall.png"), 35, 120, pt, ct, center=(124, 20, 14), span=60)
    # A1-D4's PCBA: USB-C opening in the west wall, and the part pockets in the ledge
    render(os.path.join(D, "preview-usb-c.png"), 15, 180, pu, cu, center=(0, 207.8, 48), span=45)
    pb, cb = scene(colour_by_piece=False, with_pcb=False)
    render(os.path.join(D, "preview-pcba-pockets.png"), 55, 20, pb, cb, center=(12, 165, 48), span=110)
    render(os.path.join(D, "preview-puzzle.png"), -55, -70, pu, cu, center=(224, 0, 5), span=70)
    # square posts with stand-in O-rings (2 mm clear silicone), SW corner
    ring = os.path.join(os.path.dirname(PRE), "oring_preview.stl")
    if os.path.exists(ring):
        t = read_stl(ring)
        pr, cr = pb + list(t), cb + list(shade(t, (0.75, 0.88, 0.95)))
        render(os.path.join(D, "preview-post-oring.png"), 35, -60, pr, cr, center=(99, 99, 44), span=60)
        render(os.path.join(D, "preview-posts.png"), 40, -60, pr, cr, center=(124, 124, 30), span=200)
