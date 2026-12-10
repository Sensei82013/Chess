"""nfcsim.py -- quasi-static simulator for the board's NFC reader coils (plain Python + numpy).

What it models, and how:
  coil      the spiral as concentric rings (one per turn) at the measured mean radii, each turn's
            copper cut into graded filaments, so skin and proximity effects come out of the
            solve (R(f) and L(f)); a Neumann-integral correction adds the leads, bridge and
            spiral pitch of the real polyline from the board
  pours     the GND pours as thin sheets (stream-function mesh currents on a square grid,
            cells fully inside the copper only, so the 1 mm slots stay open); eddy currents
            give the change in coil impedance and the pour-mediated coupling between coils,
            for every frequency at once from one generalized eigen-decomposition
  C         turn-to-turn capacitance from a 2D finite-difference field solve of the cross-
            section (FR4, solder mask, pours as floating conductors), weighted by the
            spiral's voltage distribution; FR4 loss tangent gives the dielectric loss
  coupling  coil-to-coil mutual inductance (free space + through the pours)
  networks  nodal analysis of the ST25R100 antenna path and any VNA set-up; S-parameters
All lengths in mm in the geometry, SI inside the physics.
"""
import heapq, json, math
import numpy as np

MU0 = 4e-7 * math.pi
EPS0 = 8.8541878128e-12
RHO_CU = 1.72e-8          # ohm*m at 20-25 C (annealed copper); PCB copper is close
MM = 1e-3


# ------------------------------------------------------------------ small maths
def ellipke(m):
    """complete elliptic integrals K(m), E(m), parameter m = k^2 (AGM), vectorised"""
    m = np.asarray(m, float)
    a = np.ones_like(m); b = np.sqrt(1 - m); c = np.sqrt(m)
    s = 0.5 * c * c; p = 1.0
    for _ in range(30):
        an = (a + b) / 2; bn = np.sqrt(a * b); c = (a - b) / 2
        p *= 2; s = s + p * c * c / 2
        a, b = an, bn
    K = math.pi / (2 * a)
    E = K * (1 - s)
    return K, E


def ring_mutual(r1, r2, dz):
    """mutual inductance (H) of coaxial circular filaments, radii r1, r2, axial offset dz (m)"""
    m = 4 * r1 * r2 / ((r1 + r2) ** 2 + dz ** 2)
    m = np.clip(m, 0, 1 - 1e-15)
    K, E = ellipke(m)
    k = np.sqrt(m)
    return MU0 * np.sqrt(r1 * r2) * ((2 / k - k) * K - 2 / k * E)


def skin_depth(f):
    return np.sqrt(RHO_CU / (math.pi * f * MU0))


def hammerstad(f, rq):
    """surface-roughness loss factor (rq in m)"""
    if rq <= 0:
        return 1.0
    return 1 + 2 / math.pi * np.arctan(1.4 * (rq / skin_depth(f)) ** 2)


# ------------------------------------------------------------------ geometry
def coil_path(coil, stack):
    """order a coil's copper from pad 1 to pad 2: list of (x, y, z) points in mm, plus widths"""
    zB, zF = 0.0, stack["core_t"] + stack["cu_t"]
    segs = [(s[0], (s[1], s[2]), (s[3], s[4]), s[5]) for s in coil["segs"]]
    key = lambda L, p: (L, round(p[0], 3), round(p[1], 3))
    adj = {}
    for i, (L, a, b, w) in enumerate(segs):
        ka, kb = key(L, a), key(L, b)
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        adj.setdefault(ka, []).append((kb, d, i)); adj.setdefault(kb, []).append((ka, d, i))
    nodes = list(adj)
    def near(L, p, r):
        return [n for n in nodes if n[0] == L and math.hypot(n[1] - p[0], n[2] - p[1]) <= r]
    for v in coil["vias"]:                      # vias join B and F nodes under them
        nb, nf = near("B", v, v[2] / 2 + 0.01), near("F", v, v[2] / 2 + 0.01)
        for a in nb:
            for c in nf:
                dz = zF - zB
                adj[a].append((c, dz, -1)); adj[c].append((a, dz, -1))
    # join nodes lying within a short gap (rounded segment ends that don't meet exactly)
    for i, a in enumerate(nodes):
        for c in nodes[i + 1:]:
            if a[0] == c[0] and 0 < math.hypot(a[1] - c[1], a[2] - c[2]) < 0.05:
                adj[a].append((c, 0.0, -2)); adj[c].append((a, 0.0, -2))
    p1, p2 = coil["pads"][0][1:], coil["pads"][1][1:]
    start = min((n for n in nodes if n[0] == "B"), key=lambda n: math.hypot(n[1] - p1[0], n[2] - p1[1]))
    goal = min((n for n in nodes if n[0] == "B"), key=lambda n: math.hypot(n[1] - p2[0], n[2] - p2[1]))
    dist, prev, pq = {start: 0.0}, {}, [(0.0, start)]
    while pq:
        d, n = heapq.heappop(pq)
        if n == goal:
            break
        if d > dist.get(n, 1e18):
            continue
        for m, w, i in adj[n]:
            if d + w < dist.get(m, 1e18):
                dist[m] = d + w; prev[m] = (n, i); heapq.heappush(pq, (d + w, m))
    path, n = [goal], goal
    while n != start:
        n = prev[n][0]; path.append(n)
    path.reverse()
    pts = [((p1[0], p1[1], zB))] + [(n[1], n[2], zB if n[0] == "B" else zF) for n in path] + [(p2[0], p2[1], zB)]
    widths = [segs[0][3]] * (len(pts) - 1)
    return np.array(pts), np.array(widths)


def resample(pts, step):
    """split a polyline (N x 3, mm) into pieces no longer than step"""
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(b - a)
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    out = np.array(out)
    keep = np.r_[True, np.linalg.norm(np.diff(out, axis=0), axis=1) > 1e-9]
    return out[keep]


def spiral_turns(pts, centre):
    """mean radius (mm) of each full turn of the B.Cu spiral, from the ordered path"""
    p = pts[pts[:, 2] == 0.0]
    ang = np.unwrap(np.arctan2(p[:, 1] - centre[1], p[:, 0] - centre[0]))
    rad = np.hypot(p[:, 0] - centre[0], p[:, 1] - centre[1])
    # the spiral proper: points further than 3 mm in from the outer radius are leads
    sweep = ang - ang[0]
    if sweep[-1] < 0:
        sweep = -sweep
    seg = np.r_[np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1), 0]
    n = int(round(sweep.max() / (2 * math.pi)))
    radii = []
    for k in range(n):
        sel = (sweep >= 2 * math.pi * k) & (sweep < 2 * math.pi * (k + 1))
        radii.append(float(np.sum(rad[sel] * seg[sel]) / np.sum(seg[sel])))
    return np.array(radii), float(sweep.max() / (2 * math.pi))


# ------------------------------------------------------------------ partial inductances
def _F(x, d):
    return x * np.arcsinh(x / d) - np.sqrt(x * x + d * d)


def parallel_filaments(l1, l2, s, d):
    """mutual (H) of parallel filaments: first from 0..l1, second from s..s+l2 along the same
    direction, perpendicular distance d (m)"""
    return MU0 / (4 * math.pi) * (_F(s + l2, d) - _F(s + l2 - l1, d) - _F(s, d) + _F(s - l1, d))


def polyline_L(pts_mm, gmd_mm, step=0.25):
    """inductance (H) of an open polyline path (Neumann, regularised at the GMD)"""
    p = resample(np.asarray(pts_mm, float), step) * MM
    a = gmd_mm * MM
    A, B = p[:-1], p[1:]
    d = B - A; L = np.linalg.norm(d, axis=1); u = d / L[:, None]
    n = len(L); total = 0.0
    for i in range(n):
        cos = u @ u[i]
        # geometry of every segment relative to segment i
        rel = A - A[i]
        s = rel @ u[i]
        perp = rel - np.outer(s, u[i])
        dist = np.maximum(np.linalg.norm(perp, axis=1), a)
        par = np.abs(cos) > 0.85
        m = np.zeros(n)
        # near-parallel pairs: exact parallel-filament formula on the projected geometry
        l2 = L * np.abs(cos)
        s2 = np.where(cos >= 0, s, s - l2)
        m[par] = np.sign(cos[par]) * parallel_filaments(L[i], l2[par], s2[par], dist[par])
        # other pairs: 3x3 Gauss on the Neumann kernel
        if np.any(~par):
            g = np.array([-math.sqrt(0.6), 0, math.sqrt(0.6)]) * 0.5 + 0.5
            wg = np.array([5, 8, 5]) / 18
            idx = np.where(~par)[0]
            acc = np.zeros(len(idx))
            for ga, wa in zip(g, wg):
                pa = A[i] + d[i] * ga
                for gb, wb in zip(g, wg):
                    pb = A[idx] + d[idx] * gb
                    r = np.sqrt(np.sum((pb - pa) ** 2, axis=1) + a * a)
                    acc += wa * wb / r
            m[idx] = MU0 / (4 * math.pi) * (d[idx] @ d[i]) * acc
        total += m.sum()
    return total


def polyline_M(p_mm, q_mm, step=1.0):
    """mutual inductance (H) of two distant open polylines (midpoint Neumann)"""
    p = resample(np.asarray(p_mm, float), step) * MM; q = resample(np.asarray(q_mm, float), step) * MM
    dp, dq = np.diff(p, axis=0), np.diff(q, axis=0)
    mp, mq = (p[:-1] + p[1:]) / 2, (q[:-1] + q[1:]) / 2
    r = np.linalg.norm(mp[:, None, :] - mq[None, :, :], axis=2)
    return MU0 / (4 * math.pi) * np.sum((dp @ dq.T) / r)


def vector_potential(seg_a, seg_b, pts):
    """A (per amp, T*m) at pts (m) from straight filaments seg_a->seg_b (m), summed"""
    A = np.zeros_like(pts)
    for a, b in zip(seg_a, seg_b):
        d = b - a; L = np.linalg.norm(d)
        if L < 1e-9:
            continue
        u = d / L
        r1 = np.linalg.norm(pts - a, axis=1); r2 = np.linalg.norm(pts - b, axis=1)
        A += MU0 / (4 * math.pi) * np.log((r1 + r2 + L) / np.maximum(r1 + r2 - L, 1e-12))[:, None] * u
    return A


# ------------------------------------------------------------------ coil (rings + filaments)
def _graded(n, w):
    """n cell edges across width w, finer at both faces (cosine grading)"""
    x = (1 - np.cos(np.linspace(0, math.pi, n + 1))) / 2
    return x * w


def coil_rings(radii_mm, w_mm, t_mm, nx=16, nz=6, rq=0.8e-6):
    """returns a function f -> (R, L) per amp for the series rings, with skin and proximity"""
    xs = _graded(nx, w_mm * MM); zs = _graded(nz, t_mm * MM)
    fil = []
    for k, R in enumerate(radii_mm):
        for i in range(nx):
            for j in range(nz):
                dx, dz = xs[i + 1] - xs[i], zs[j + 1] - zs[j]
                fil.append((k, R * MM - w_mm * MM / 2 + (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2, dx, dz))
    fil = np.array(fil)
    turn, r, z, dx, dz = fil[:, 0].astype(int), fil[:, 1], fil[:, 2], fil[:, 3], fil[:, 4]
    nf, nk = len(fil), len(radii_mm)
    M = ring_mutual(r[:, None], r[None, :], z[:, None] - z[None, :])
    gmd = 0.2235 * (dx + dz)
    np.fill_diagonal(M, MU0 * r * (np.log(8 * r / gmd) - 2))
    Rf = RHO_CU * 2 * math.pi * r / (dx * dz)
    P = np.zeros((nf, nk)); P[np.arange(nf), turn] = 1

    def zf(f):
        w = 2 * math.pi * f
        Z = np.diag(Rf) + 1j * w * M
        A = np.block([[Z, -P], [P.T, np.zeros((nk, nk))]])
        rhs = np.r_[np.zeros(nf), np.ones(nk)]
        sol = np.linalg.solve(A, rhs)
        V = sol[nf:].sum()
        return V.real * hammerstad(f, rq), V.imag / w
    zf.length_m = float(np.sum(2 * math.pi * np.asarray(radii_mm) * MM))
    zf.rdc = float(RHO_CU * zf.length_m / (w_mm * t_mm * MM * MM))
    return zf


# ------------------------------------------------------------------ pour sheets
class Sheet:
    """GND pours in a window as stream-function cells; ΔZ between coils for any frequency"""

    def __init__(self, geom, masks, window_mm, h_mm, layers, coil_paths, cu_t_mm, z_of_layer):
        x0, y0, x1, y1 = window_mm
        px, gx0, gy0 = geom["pour"]["px"], geom["pour"]["x0"], geom["pour"]["y0"]
        nx, ny = int(round((x1 - x0) / h_mm)), int(round((y1 - y0) / h_mm))
        cells = []                       # (layer, ix, iy)
        sub = max(2, int(round(h_mm / px)))
        for L in layers:
            m = masks[L]
            for iy in range(ny):
                for ix in range(nx):
                    cx0 = (x0 + ix * h_mm - gx0) / px; cy0 = (y0 + iy * h_mm - gy0) / px
                    a, b = int(round(cx0)), int(round(cy0))
                    blk = m[b:b + sub, a:a + sub]
                    if blk.size and blk.shape == (sub, sub) and blk.all():
                        cells.append((L, ix, iy))
        self.cells = cells
        n = len(cells)
        self.n = n
        idx = {c: k for k, c in enumerate(cells)}
        h = h_mm * MM
        # edges of every cell: bottom (+x), right (+y), top (-x), left (-y) for a counter-clockwise loop
        # edge geometry: orientation, start point (x, y, z) in m, sign in the loop
        ex, ey, ez, eo, es, ec = [], [], [], [], [], []
        for k, (L, ix, iy) in enumerate(cells):
            X = (x0 + ix * h_mm) * MM; Y = (y0 + iy * h_mm) * MM; Z = z_of_layer[L] * MM
            for (o, sx, sy, sg) in (("x", X, Y, +1), ("y", X + h, Y, +1), ("x", X, Y + h, -1), ("y", X, Y, -1)):
                ex.append(sx); ey.append(sy); ez.append(Z); eo.append(o == "x"); es.append(sg); ec.append(k)
        self.ex, self.ey, self.ez = np.array(ex), np.array(ey), np.array(ez)
        self.eo, self.es, self.ec = np.array(eo), np.array(es, float), np.array(ec)
        self.h = h
        a = 0.2235 * (h + cu_t_mm * MM)
        E = len(self.ex)
        # loop inductance: L[k1,k2] = sum over the two cells' same-orientation edges (slots 0,2 run
        # along x, slots 1,3 along y; edge 4k+s belongs to cell k) of sign * partial inductance.
        # Edges are strips of width h: the self term uses the strip's GMD, side-by-side strips in
        # one layer the GMD of two collinear widths, everything else the filament distance.
        Lm = np.zeros((n, n))
        sl = lambda s: np.arange(n) * 4 + s
        chunk = max(64, int(4e6 // max(n, 1)))
        for s1, s2 in ((0, 0), (0, 2), (2, 0), (2, 2), (1, 1), (1, 3), (3, 1), (3, 3)):
            e1, e2 = sl(s1), sl(s2)
            xdir = s1 in (0, 2)
            ax1 = np.where(xdir, self.ex[e1], self.ey[e1]); ax2 = np.where(xdir, self.ex[e2], self.ey[e2])
            pr1 = np.where(xdir, self.ey[e1], self.ex[e1]); pr2 = np.where(xdir, self.ey[e2], self.ex[e2])
            for r0 in range(0, n, chunk):
                r = slice(r0, min(n, r0 + chunk))
                dpr = np.abs(pr1[r][:, None] - pr2[None, :])
                dz = self.ez[e1][r][:, None] - self.ez[e2][None, :]
                d = np.sqrt(dpr ** 2 + dz ** 2)
                coplanar = (np.abs(dz) < 1e-9) & (dpr > 0.5 * h)
                D = np.where(coplanar, dpr, 1.0)
                lng = ((D + h) ** 2 * np.log(D + h) + np.where(D > h, (D - h) ** 2 * np.log(np.maximum(D - h, 1e-30)), 0)
                       - 2 * D ** 2 * np.log(D)) / (2 * h * h) - 1.5
                d = np.where(coplanar, np.exp(lng), np.maximum(d, a))
                M = parallel_filaments(h, h, ax2[None, :] - ax1[r][:, None], d)
                Lm[r] += M * (self.es[e1][r][:, None] * self.es[e2][None, :])
        self.L = (Lm + Lm.T) / 2
        del Lm
        # resistance: each edge's current is the difference of its two cells' loop currents;
        # edge resistance Rs (square strip). K = sum over edges of incidence products.
        key = {}
        for e in range(E):
            k = self.ec[e]
            L_, ix, iy = cells[k]
            o = self.eo[e]
            # identify the physical edge by its start point and orientation
            kk = (L_, o, round(self.ex[e] / h), round(self.ey[e] / h))
            key.setdefault(kk, []).append((k, self.es[e]))
        K = np.zeros((n, n))
        for lst in key.values():
            for (ka, sa) in lst:
                for (kb, sb) in lst:
                    K[ka, kb] += sa * sb
        self.K = K
        # coupling of every coil to every loop: A along each edge times h
        mid = np.c_[self.ex + np.where(self.eo, h / 2, 0), self.ey + np.where(self.eo, 0, h / 2), self.ez]
        self.Mc = np.zeros((n, len(coil_paths)))
        for j, pts in enumerate(coil_paths):
            p = np.asarray(pts) * MM
            A = vector_potential(p[:-1], p[1:], mid)
            comp = np.where(self.eo, A[:, 0], A[:, 1]) * h * self.es
            np.add.at(self.Mc[:, j], self.ec, comp)
        # generalized eigen-decomposition K v = lam L v  (L = G G^T)
        G = np.linalg.cholesky(self.L); del self.L
        Gi = np.linalg.inv(G); del G
        S = Gi @ self.K; del self.K
        S = S @ Gi.T
        S = (S + S.T) / 2
        lam, U = np.linalg.eigh(S); del S
        self.lam = lam
        self.W = U.T @ (Gi @ self.Mc)         # modal coupling (V = Gi^T U, W = V^T Mc)
        del Gi, U

    def dZ(self, f, rs):
        """change of the coils' impedance matrix (ohm) at f, sheet resistance rs (ohm/sq)"""
        w = 2 * math.pi * f
        d = 1 / (rs * self.lam + 1j * w)
        return w * w * (self.W.T * d) @ self.W


def sheet_resistance(f, t_mm, rq=0.8e-6):
    """ohm/square of a copper sheet (one-sided skin approximation, roughness)"""
    t = t_mm * MM
    dl = skin_depth(f)
    return RHO_CU / (dl * (1 - math.exp(-t / dl))) * hammerstad(f, rq)


# ------------------------------------------------------------------ capacitance (2D FD)
def cross_section_C(turn_x_mm, w_mm, stack, pours, h_mm=0.02, extent=(-6.0, 18.0), zext=(-4.0, 5.5),
                    eps_mask=3.5, solve_tol=1e-7, maxit=20000):
    """Maxwell capacitance matrix (F/m) of the turns and floating pours in the cross-section.
    turn_x_mm: inner-edge x of each turn on B.Cu (z<0); pours: list of (layer, x_start_mm)
    (copper from x_start outward). Domain edges are Neumann (no ground). Returns (C, C_air)."""
    cu, core, mk = stack["cu_t"], stack["core_t"], stack["mask_t"]
    pours = [(L, x) for L, x in pours if x < extent[1] - 1.0]      # copper beyond the domain: no effect
    xs = np.arange(extent[0], extent[1] + 1e-9, h_mm)
    zs = np.arange(zext[0], zext[1] + 1e-9, h_mm)
    X, Zg = np.meshgrid(xs, zs)            # z: FR4 from 0 to core, B.Cu just below 0, F.Cu above core
    cond = np.full(X.shape, -1, int)
    names = []
    # copper is thinner than a grid step: give each layer the grid rows inside it, or at
    # least the row nearest its middle
    def rows(zlo, zhi):
        m = (zs >= zlo - 1e-9) & (zs <= zhi + 1e-9)
        if not m.any():
            m = np.zeros(len(zs), bool); m[int(np.argmin(abs(zs - (zlo + zhi) / 2)))] = True
        return m[:, None] & np.ones(len(xs), bool)[None, :]
    rB, rF = rows(-cu, 0.0), rows(core, core + cu)
    for k, x in enumerate(turn_x_mm):
        cond[(X >= x) & (X <= x + w_mm) & rB] = len(names); names.append(f"T{k}")
    for L, xs0 in pours:
        cond[(X >= xs0) & (rB if L == "B" else rF)] = len(names); names.append(f"P{L}")

    def solve_all(eps):
        n = len(names); C = np.zeros((n, n))
        free = cond < 0
        # link permittivities (harmonic mean) right and up
        ex_ = 2 * eps[:, 1:] * eps[:, :-1] / (eps[:, 1:] + eps[:, :-1])
        ez_ = 2 * eps[1:, :] * eps[:-1, :] / (eps[1:, :] + eps[:-1, :])

        def lap(phi):                       # sum over links of eps * (phi_neighbour - phi_node)
            out = np.zeros_like(phi)
            fx = ex_ * (phi[:, 1:] - phi[:, :-1]); fz = ez_ * (phi[1:, :] - phi[:-1, :])
            out[:, :-1] += fx; out[:, 1:] -= fx; out[:-1, :] += fz; out[1:, :] -= fz
            return out
        diag = np.zeros(eps.shape)
        diag[:, :-1] += ex_; diag[:, 1:] += ex_; diag[:-1, :] += ez_; diag[1:, :] += ez_
        Minv = np.where(free, 1 / np.maximum(diag, 1e-30), 0)
        for i in range(n):
            phi0 = np.where(cond == i, 1.0, 0.0)
            b = lap(phi0); b[~free] = 0          # A x = b with A = -lap on the free nodes (SPD)
            x = np.zeros_like(phi0); r = b.copy()
            zr = Minv * r; p = zr.copy(); rz = np.sum(r * zr); b0 = math.sqrt(np.sum(b * b))
            for it in range(maxit):
                Ap = -lap(p); Ap[~free] = 0
                al = rz / np.sum(p * Ap)
                x += al * p; r -= al * Ap
                if math.sqrt(np.sum(r * r)) < solve_tol * b0:
                    break
                zr = Minv * r; rz2 = np.sum(r * zr); p = zr + rz2 / rz * p; rz = rz2
            res = lap(x + phi0)                  # charge on a conductor = -eps0 * sum of lap there
            for j in range(n):
                C[j, i] = -np.sum(res[cond == j]) * EPS0
        return C

    eps = np.ones(X.shape)
    eps[(Zg > 0) & (Zg < core)] = stack["eps_r"]
    eps[(Zg <= 0) & (Zg > -cu - mk) & (cond < 0)] = eps_mask       # solder mask over B.Cu side
    eps[(Zg >= core) & (Zg < core + cu + mk) & (cond < 0)] = eps_mask
    C = solve_all(eps)
    C_air = solve_all(np.ones(X.shape))
    return C, C_air, names


def spiral_C_eff(Cpul, names, radii_mm):
    """effective parallel capacitance (F) of the spiral: per-unit-length Maxwell matrix with
    floating pours eliminated, turn k at potential (k + u)/N along the winding (outer end = 0)"""
    t = [i for i, n in enumerate(names) if n.startswith("T")]
    p = [i for i, n in enumerate(names) if n.startswith("P")]
    Ctt = Cpul[np.ix_(t, t)]
    if p:
        Ctt = Ctt - Cpul[np.ix_(t, p)] @ np.linalg.solve(Cpul[np.ix_(p, p)], Cpul[np.ix_(p, t)])
    N = len(t)
    u = np.linspace(0, 1, 201)
    V = (np.arange(N)[:, None] + u[None, :]) / N           # turn k (0 = outer) potential
    r = np.asarray(radii_mm) * MM
    W = 0.0
    for i in range(N):
        for j in range(N):
            W += 0.5 * Ctt[i, j] * np.trapezoid(V[i] * V[j], u) * 2 * math.pi * math.sqrt(r[i] * r[j])
    return 2 * W


# ------------------------------------------------------------------ circuits
def nodal_Z(f, elements, a, b, nodes):
    """impedance between nodes a and b of a network: elements = [(n1, n2, Z(f) callable)]"""
    idx = {n: i for i, n in enumerate(nodes)}
    Y = np.zeros((len(nodes), len(nodes)), complex)
    for n1, n2, z in elements:
        y = 1 / z(f)
        for p, q in ((n1, n2),):
            i, j = idx[p], idx[q]
            Y[i, i] += y; Y[j, j] += y; Y[i, j] -= y; Y[j, i] -= y
    # inject 1 A at a, ground b
    keep = [i for i, n in enumerate(nodes) if n != b]
    Yr = Y[np.ix_(keep, keep)]
    I = np.zeros(len(keep), complex); I[keep.index(idx[a])] = 1
    V = np.linalg.solve(Yr + 1e-15 * np.eye(len(keep)), I)
    return V[keep.index(idx[a])]


def z_to_s(Z, z0=50.0):
    Z = np.atleast_2d(Z); n = Z.shape[0]
    I = np.eye(n)
    return (Z - z0 * I) @ np.linalg.inv(Z + z0 * I)


def write_touchstone(path, freqs, S, comment, z0=50.0):
    """S: array (nf, n, n); Touchstone v1, RI format"""
    n = S.shape[1]
    with open(path, "w") as fh:
        for line in comment.splitlines():
            fh.write("! " + line + "\n")
        fh.write(f"# Hz S RI R {z0:g}\n")
        for f, s in zip(freqs, S):
            if n == 1:
                vals = [s[0, 0]]
            else:                         # 2-port order: S11 S21 S12 S22
                vals = [s[0, 0], s[1, 0], s[0, 1], s[1, 1]]
            fh.write(f"{f:.6e} " + " ".join(f"{v.real:.9e} {v.imag:.9e}" for v in vals) + "\n")


def read_touchstone(path):
    """minimal Touchstone v1 reader: returns freqs (Hz), S (nf, n, n), z0"""
    unit, fmt, z0 = 1e9, "MA", 50.0
    rows = []
    for line in open(path):
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            t = line[1:].upper().split()
            unit = {"HZ": 1, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}.get(t[0], 1e9)
            fmt = next((x for x in t if x in ("RI", "MA", "DB")), "MA")
            if "R" in t:
                z0 = float(t[t.index("R") + 1])
            continue
        rows.append([float(x) for x in line.split()])
    data = np.array(rows)
    nport = 1 if data.shape[1] == 3 else 2
    f = data[:, 0] * unit
    v = data[:, 1:]
    def cplx(a, b):
        if fmt == "RI":
            return a + 1j * b
        if fmt == "MA":
            return a * np.exp(1j * np.radians(b))
        return 10 ** (a / 20) * np.exp(1j * np.radians(b))
    if nport == 1:
        S = cplx(v[:, 0], v[:, 1])[:, None, None]
    else:
        s11, s21, s12, s22 = [cplx(v[:, 2 * k], v[:, 2 * k + 1]) for k in range(4)]
        S = np.stack([np.stack([s11, s12], -1), np.stack([s21, s22], -1)], -2)
    return f, S, z0


def extract_coil_numbers(freqs, Z):
    """the test plan's Step 2 numbers from a 1-port impedance sweep"""
    w = 2 * np.pi * freqs
    i1 = int(np.argmin(np.abs(freqs - 1e6)))
    i13 = int(np.argmin(np.abs(freqs - 13.56e6)))
    X = Z.imag
    fres, rp = None, None
    for k in range(i1, len(freqs) - 1):
        if X[k] > 0 and X[k + 1] <= 0:
            t = X[k] / (X[k] - X[k + 1])
            fres = freqs[k] + t * (freqs[k + 1] - freqs[k])
            rp = Z.real[k] + t * (Z.real[k + 1] - Z.real[k])
            break
    return {"L_1MHz_nH": X[i1] / w[i1] * 1e9, "R_1MHz_mohm": Z.real[i1] * 1e3,
            "L_13MHz_nH": X[i13] / w[i13] * 1e9, "R_13MHz_ohm": Z.real[i13],
            "Q_13MHz": X[i13] / Z.real[i13], "f_res_MHz": fres / 1e6 if fres else None,
            "Rp_kohm": rp / 1e3 if rp else None}
