"""Stand-in O-rings for the base previews (render_base.py): a 2 mm tube along each ring's
path, as an STL in _build/. Numbers copied from make_base.py (square posts, RING_CUT):
ring centre on the octagon of apothem 17.25 at Z 51.1; on the 4 centre posts it cuts the
inner corner along u + v = 14.5."""
import math, os, struct
import numpy as np
import paths

C, SQ_C = 224.0, [49.0 + 50 * i for i in range(8)]
APO, Z, R, CUT = 17.25, 51.1, 1.0, 14.5


def path(cx, cy):
    r = APO / math.cos(math.pi / 8)
    P = [(r * math.cos(math.pi / 8 + k * math.pi / 4), r * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
    if max(abs(cx - C), abs(cy - C)) >= 50:
        return [(cx + u, cy + v) for u, v in P]
    su, sv = (1 if C > cx else -1), (1 if C > cy else -1)
    Q = [(u * su, v * sv) for u, v in P]
    out = []
    for i in range(8):
        a, b = Q[i], Q[(i + 1) % 8]
        fa, fb = a[0] + a[1] - CUT, b[0] + b[1] - CUT
        if fa <= 0:
            out.append(a)
        if fa * fb < 0:
            t = fa / (fa - fb)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return [(cx + su * u, cy + sv * v) for u, v in out]


def tube(pts, n=12):
    """Mitred tube round a closed polyline: one ring of n points per vertex."""
    P = np.array([(x, y, Z) for x, y in pts]); m = len(P)
    rings = []
    for i in range(m):
        d1 = P[i] - P[i - 1]; d2 = P[(i + 1) % m] - P[i]
        d1 /= np.linalg.norm(d1); d2 /= np.linalg.norm(d2)
        t = d1 + d2; t /= np.linalg.norm(t)
        side = np.cross(t, [0, 0, 1.0]); side /= np.linalg.norm(side)
        k = 1 / max(np.dot(side, np.cross(d1, [0, 0, 1.0]) / np.linalg.norm(np.cross(d1, [0, 0, 1.0]))), 0.3)
        rings.append([P[i] + R * (k * math.cos(a) * side + math.sin(a) * np.array([0, 0, 1.0]))
                      for a in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    tris = []
    for i in range(m):
        A, B = rings[i], rings[(i + 1) % m]
        for j in range(n):
            tris += [(A[j], B[j], B[(j + 1) % n]), (A[j], B[(j + 1) % n], A[(j + 1) % n])]
    return tris


tris = [t for x in SQ_C for y in SQ_C for t in tube(path(x, y))]
out = os.path.join(paths.BUILD, "oring_preview.stl")
with open(out, "wb") as f:
    f.write(b"\0" * 80 + struct.pack("<I", len(tris)))
    for t in tris:
        f.write(struct.pack("<3f", 0, 0, 0) + b"".join(struct.pack("<3f", *v) for v in t) + b"\0\0")
print("wrote", out, len(tris), "triangles")
