"""Sculpts the shark as a solid field and meshes it. Metres: +x runs from snout to tail, z up.

The mouth is modelled half open. Jaw points also remember where they sit when closed, so skin
patterns stay continuous and the jaw bone can swing the mouth shut or wide.
"""
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parents[1] / 'cache'
REST = np.radians(32)                  # how far open the sculpt is
HX, HZ = 0.80, -0.185                  # jaw hinge

X = [-.02, .0, .02, .06, .13, .22, .28, .36, .50, .70, .95, 1.3, 1.75, 2.3, 2.9, 3.45, 3.9, 4.2, 4.42, 4.62]
W = [.002, .012, .045, .080, .125, .172, .200, .232, .285, .345, .410, .470, .495, .440, .315, .190, .110, .092, .075, .02]
T = [.002, .012, .040, .070, .106, .146, .170, .200, .250, .315, .385, .455, .500, .455, .335, .210, .125, .090, .075, .02]
B = [.002, .010, .032, .056, .092, .140, .205, .258, .318, .388, .455, .512, .540, .465, .320, .185, .105, .080, .070, .02]
fw, ft, fb = (PchipInterpolator(X, v) for v in (W, T, B))


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


smax = lambda a, b, k: -smin(-a, -b, k)
lip = lambda x: -.122 - .063 * np.clip((x - .2) / .6, -.5, 1.2) + .020 * np.sin(np.pi * np.clip((x - .2) / .6, 0, 1))


def trunk(x, y, z):
    xc = np.clip(x, -.02, 4.62)
    w, t, b = fw(xc), ft(xc), fb(xc)
    h = np.where(z > 0, t, b)
    n = np.where(z > 0, 2.05, 2.30)
    r = ((np.abs(y) / w) ** n + (np.abs(z) / h) ** n) ** (1 / n)
    d = (r - 1) * np.minimum(w, h) * .92
    return d + np.maximum(-.02 - x, 0) + np.maximum(x - 4.62, 0)


def close(x, z, a=REST):
    """Undoes the jaw opening."""
    dx, dz = x - HX, z - HZ
    c, s = np.cos(a), np.sin(a)
    return HX + c * dx + s * dz, HZ - s * dx + c * dz


def swing(x, z, a=REST):
    return close(x, z, -a)


def plan(x, y):
    """Outline of the mouth seen from below: negative inside the lips."""
    q = np.abs(y) / .335
    g = (x - .190) / .60 - q ** 1.82
    return -g / np.sqrt(1 / .36 + (1.82 / .335 * q ** .82) ** 2)


def field(x, y, z):
    skin = trunk(x, y, z)
    # Snout: slightly flattened on top, with a soft keel to each nostril.
    under = np.minimum(lip(x) - z, HX - x)
    upper = smax(skin, under, .034)
    xj, zj = close(x, z)
    jaw = smax(trunk(xj, y, zj), -np.minimum(lip(xj) - zj, HX + .05 - xj), .016)
    jaw = smax(jaw, plan(xj, y) - .004 - .35 * np.clip(xj - .5, 0, 1), .05)
    # The jaw narrows into the cheek so no corner shows at the hinge.
    jaw = jaw + .040 * np.clip((xj - .60) / .22, 0, 1) ** 2 * np.clip((zj + .30) / .12, 0, 1)
    d = smin(upper, jaw, .035 + .055 * np.clip((x - .58) / .15, 0, 1))
    # Hollow both jaws, leaving a rim for lip and gum, then open the throat behind them.
    o = plan(x, y)
    dome = .125 * np.sqrt(np.clip((-o - .052) / .17, 0, 1))
    roof = np.maximum(np.maximum(o + .052, z - lip(x) - dome), x - 1.0)
    oj = plan(xj, y)
    tongue = .034 * np.exp(-(y / .095) ** 4 - ((xj - .60) / .17) ** 4)
    bowl = -tongue + .085 * np.sqrt(np.clip((-oj - .050) / .15, 0, 1))
    floor = np.maximum(np.maximum(oj + .050, lip(xj) - zj - bowl), xj - .95)
    roof, floor = np.maximum(roof, -(z - lip(x)) - .30), np.maximum(floor, (zj - lip(xj)) - .30)
    # Neither hollow may cut into the opposite jaw.
    floor, roof = np.maximum(floor, z - lip(x)), np.maximum(roof, lip(xj) - zj)
    s = np.clip((x - .62) / 1.5, 0, 1)
    gullet = np.sqrt((y / 1.12) ** 2 + (z - (-.235 + .15 * s)) ** 2) - (.185 - .075 * s)
    gullet = np.maximum(gullet, np.maximum(.60 - x, x - 2.1))
    # Gill arches line the throat; skin always stays at least 3 cm thick around the hollows.
    gullet = gullet + .016 * np.sin(2 * np.pi * (x + .10 * np.abs(y)) / .082) * np.clip((x - .74) / .08, 0, 1)
    hollow = smin(smin(roof, floor, .03), gullet, .03)
    above = np.clip((z - lip(x) - .02) / .03, 0, 1) * (x < 1.05)
    below = np.clip((lip(xj) - zj - .02) / .03, 0, 1) * (x < .9)
    guts = np.minimum(trunk(x, y, z), np.where(xj < HX, trunk(xj, y, zj), 9))
    hollow = np.maximum(hollow, guts + .035 * (x > .9))
    hollow = np.where(above > 0, np.maximum(hollow, trunk(x, y, z) + .045 * above), hollow)
    hollow = np.where(below > 0, np.maximum(hollow, np.maximum(np.minimum(trunk(xj, y, zj), np.where(x > .6, trunk(x, y, z), 9)), plan(xj, y) - 9 * (xj > .72)) + .032 * below), hollow)
    d = smax(d, -hollow, .022)
    # Five gill slits: each a sharp cut with a raised flap in front of it.
    side = np.clip((np.abs(y) - .12) / .12, 0, 1)
    for i in range(5):
        gx = 1.05 + i * .078 + .16 * (z + .06) ** 2 * 1.5 + .025 * z
        span = np.clip((.25 - i * .012 - np.abs(z + .085)) / .07, 0, 1) * side
        q = x - gx
        d = d + span * (.026 * np.exp(-(q / .0085) ** 2) - .0105 * np.exp(-((q + .026) / .020) ** 2))
    ay = np.abs(y)
    # Nostrils: short slanted slits under the snout.
    nx, ny, nz = x - .118, ay - .078, z + .052
    u, v = nx * .75 + ny * .66, -nx * .66 + ny * .75
    d = d + .022 * np.exp(-(u / .020) ** 2 - (v / .0065) ** 2 - (nz / .045) ** 2)
    # Eye socket with a heavy brow.
    ex, ez = x - .405, z - .052
    e2 = ex ** 2 + ez ** 2
    d = d + np.where(ay > .12, .016 * np.exp(-e2 / .0225 ** 2) - .0085 * np.exp(-((np.sqrt(e2) - .038) / .013) ** 2) - .006 * np.exp(-(ex / .07) ** 2 - ((ez - .045) / .018) ** 2), 0)
    # Skin folds gather above the lip when the jaws open.
    f = z - lip(x)
    fold = np.exp(-((f - .035) / .032) ** 2) * np.clip((x - .2) / .1, 0, 1) * np.clip((.74 - x) / .1, 0, 1)
    d = d - .0050 * fold * np.sin(f * 420 + 5 * np.sin(x * 9))
    # Bulge of jaw muscle in front of the gills.
    d = d - .009 * np.exp(-((x - .90) / .17) ** 2 - ((z + .08) / .15) ** 2) * side
    return d


def mesh(step=.0062):
    x = np.arange(-.05, 4.68, step, dtype=np.float32)
    y = np.arange(-step * 2, .56, step, dtype=np.float32)
    z = np.arange(-.80, .56, step, dtype=np.float32)
    F = np.empty((len(x), len(y), len(z)), np.float32)
    Y, Z = np.meshgrid(y, z, indexing='ij')
    for i in range(0, len(x), 24):
        F[i:i + 24] = field(x[i:i + 24, None, None], Y[None], Z[None])
    F = gaussian_filter(F, .7)
    # Mirror so both sides share one seam-free surface.
    F = np.concatenate([F[:, :2:-1], F[:, 2:]], 1)
    v, f, _, _ = marching_cubes(F, 0)
    n = len(y) - 3
    v = np.stack([x[0] + v[:, 0] * step, (v[:, 1] - n) * step, z[0] + v[:, 2] * step], 1)
    return v.astype(np.float32), f[:, ::-1].astype(np.int32)


def outline(inset, back, count):
    """Points along the arch of the mouth, evenly spaced, in the lip plane."""
    xs = np.linspace(.15, back, 700)
    ys = np.linspace(0, .5, 900)
    inside = plan(xs[:, None], ys[None]) < -inset
    ok = inside[:, 0]
    xs, w = xs[ok], np.array([ys[r][-1] if r.any() else 0 for r in inside[ok]])
    left = np.stack([xs[::-1], w[::-1]], 1)
    arc = np.concatenate([left, np.stack([xs, -w], 1)])
    arc = np.stack([np.convolve(np.pad(arc[:, k], 12, 'edge'), np.ones(25) / 25, 'valid') for k in (0, 1)], 1)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(arc, axis=0), axis=1))]
    t = np.linspace(0, s[-1], count)
    p = np.stack([np.interp(t, s, arc[:, k]) for k in (0, 1)], 1)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return p, np.stack([-d[:, 1], d[:, 0]], 1), s[-1]


def tooth(height, width, thick, curve, notch, rng, rows=15, cols=17):
    """One serrated blade: u across, h from root to tip, bulged on the tongue side."""
    h, u = np.linspace(-.28, 1, rows)[:, None], np.linspace(-1, 1, cols)[None]
    half = np.where(h > 0, (1 - np.clip(h, 0, 1)) ** (1.0 if notch else .82), 1 - .35 * (h / .28) ** 2)
    edge = 1 + .045 * np.sin(h * 95) * (np.abs(u) > .95) * (h > 0) * (h < .93)
    X_ = u * half * edge * width / 2 + curve * width * np.clip(h, 0, 1) ** 2
    body = np.sqrt(np.clip(1 - u ** 2, 0, 1)) * half ** .6
    Zs = np.broadcast_to(h * height, X_.shape)
    front = np.stack([X_, -.22 * body * thick, Zs], -1)
    rear = np.stack([X_, .78 * body * thick, Zs], -1)
    v = np.concatenate([front.reshape(-1, 3), rear.reshape(-1, 3)])
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing='ij')
    a = (i * cols + j).ravel()
    q = np.stack([a, a + 1, a + cols + 1, a + cols], 1)
    return v, np.concatenate([q, q[:, ::-1] + rows * cols])


def teeth():
    rng = np.random.default_rng(31)
    sets = {}
    for name, count, back in (('upper', 26, .70), ('lower', 24, .69)):
        V, Fc, base = [], [], 0
        for row in range(3):
            p, out, length = outline(.034 + row * .020, back, count + 2)
            for k in range(1, count + 1):
                c = abs(k - (count + 1) / 2) / (count / 2)          # 0 in front, 1 at the corner
                if row and rng.random() < .10:
                    continue
                size = (1 - .62 * c ** 1.7) * (1 - .10 * row) * rng.uniform(.90, 1.07)
                big = .062 if name == 'upper' else .056
                gap = length / count
                wide = gap * (1.12 if name == 'upper' else .80) * (1 - .10 * c)
                v, f = tooth(big * size, wide, .0120 * size + .002, np.sign(p[k, 1]) * .10 * c * (-1 if name == 'upper' else 1), name == 'lower', rng)
                lean = np.radians(8 - 34 * row + rng.normal(0, 4)) if name == 'upper' else np.radians(12 - 32 * row + rng.normal(0, 5))
                roll = rng.normal(0, .07)
                o = np.array([out[k, 0], out[k, 1], 0])
                o = o if o @ [p[k, 0] - .55, p[k, 1], 0] > 0 else -o
                side = np.array([-o[1], o[0], 0])
                down = np.array([0, 0, -1. if name == 'upper' else 1.])
                tip = down * np.cos(lean) + o * np.sin(lean)
                nrm = o * np.cos(lean) - down * np.sin(lean)
                sx = side * np.cos(roll) + tip * np.sin(roll)
                tx = tip * np.cos(roll) - side * np.sin(roll)
                at = np.array([p[k, 0], p[k, 1], lip(p[k, 0])]) + down * (-.004 - .014 * row)
                w = at + v[:, :1] * sx - v[:, 1:2] * nrm + v[:, 2:] * tx
                if name == 'lower':
                    x2, z2 = swing(w[:, 0], w[:, 2])
                    w = np.stack([x2, w[:, 1], z2], 1)
                if np.dot(np.cross(sx, tx), nrm) > 0:
                    f = f[:, ::-1]
                V.append(w); Fc.append(f + base); base += len(w)
        sets[name] = (np.concatenate(V).astype(np.float32), np.concatenate(Fc).astype(np.int32))
    return sets


def gums():
    """A swollen ridge along each jaw that the teeth stand in."""
    rng = np.random.default_rng(8)
    sets = {}
    for name, back in (('upper', .74), ('lower', .73)):
        p, out, length = outline(.050, back, 420)
        n, m = len(p), 22
        a = np.linspace(0, 2 * np.pi, m, endpoint=False)
        o = out * np.sign((out * (p - [.55, 0])).sum(1, keepdims=True))
        s = np.linspace(0, 1, n)
        lumps = 1 + .13 * np.sin(s * np.pi * 52) ** 2 + .10 * np.interp(np.arange(n), np.arange(0, n, 9), rng.normal(0, 1, len(np.arange(0, n, 9))))
        taper = np.clip(np.minimum(s, 1 - s) / .05, .15, 1) ** .5
        rx, rz = .028 * taper * (1 + .05 * lumps), .016 * taper * lumps
        z0 = lip(p[:, 0]) + (.012 if name == 'upper' else -.012)
        V = np.stack([p[:, None, 0] + o[:, None, 0] * np.cos(a) * rx[:, None] - o[:, None, 0] * .008,
                      p[:, None, 1] + o[:, None, 1] * np.cos(a) * rx[:, None] - o[:, None, 1] * .008,
                      z0[:, None] + np.sin(a) * rz[:, None]], -1).reshape(-1, 3)
        if name == 'lower':
            x2, z2 = swing(V[:, 0], V[:, 2])
            V = np.stack([x2, V[:, 1], z2], 1)
        i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
        A, B_ = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
        sets[name] = (V.astype(np.float32), np.stack([A, B_, B_ + m, A + m], 1).astype(np.int32))
    return sets


def fin(root, tip_dir, span, chord0, chord1, sweep, thick, curl=0., bow=.12, ragged=.004, seed=1, ns=70, nc=44):
    """A blade with an aerofoil section. root: leading-edge base; sweep: how far the tip trails back."""
    rng = np.random.default_rng(seed)
    d = np.array(tip_dir, float); d /= np.linalg.norm(d)
    s = np.linspace(-.12, 1, ns)
    lead = sweep * np.clip(s, 0, 1) ** 1.35 - bow * np.sin(np.pi * np.clip(s, 0, 1)) * chord0 * .35
    chord = chord0 + (chord1 - chord0) * np.clip(s, 0, 1) ** .85
    chord = chord * np.sqrt(np.clip((1.004 - s) / .10, 0, 1)) + .004
    nick = np.interp(s, np.linspace(-.12, 1, 60), np.abs(rng.normal(0, 1, 60)) ** 2.2)
    chord -= gaussian_filter(nick, .8) * ragged * np.clip((s - .08) / .1, 0, 1)
    c = (1 - np.cos(np.linspace(0, np.pi, nc))) / 2
    t = 5 * (.2969 * np.sqrt(c) - .1260 * c - .3516 * c ** 2 + .2843 * c ** 3 - .1036 * c ** 4)
    up = np.cross(d, [1., 0, 0]); up /= np.linalg.norm(up)
    th = thick * (1 - .72 * np.clip(s, 0, 1))
    P = []
    for sign in (1, -1):
        base = np.array(root)[None, None] + d * (s * span)[:, None, None] + np.array([1., 0, 0]) * (lead[:, None] + chord[:, None] * c[None])[..., None]
        P.append(base + up * (sign * t[None] * th[:, None] * chord[:, None] / chord0 + (curl * np.clip(s, 0, 1) ** 2)[:, None])[..., None])
    V = np.concatenate([P[0], P[1][:, -2:0:-1]], 1)
    n, m = V.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    A, B_ = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
    return V.reshape(-1, 3).astype(np.float32), np.stack([A, B_, B_ + m, A + m], 1).astype(np.int32)


def tail(ns=150, nc=44):
    """One crescent blade from the lower tip to the slightly longer upper tip."""
    s = np.linspace(-1, 1, ns)
    a = np.abs(s)
    z = np.where(s > 0, .74, .60) * s
    bend = np.sqrt(a ** 2 + .035) - np.sqrt(.035)
    lead = 4.26 + .72 * bend ** 1.12 * np.where(s > 0, 1.05, .88)
    chord = (.085 + .30 * np.exp(-(a / .30) ** 1.5)) * np.sqrt(np.clip((1.003 - a) / .12, 0, 1)) + .004
    c = (1 - np.cos(np.linspace(0, np.pi, nc))) / 2
    t = 5 * (.2969 * np.sqrt(c) - .1260 * c - .3516 * c ** 2 + .2843 * c ** 3 - .1036 * c ** 4)
    th = .016 + .030 * np.exp(-(a / .22) ** 2)
    P = [np.stack([lead[:, None] + chord[:, None] * c, sg * t * th[:, None] * np.sqrt(chord[:, None] / .385), np.broadcast_to(z[:, None], (ns, nc))], -1) for sg in (1, -1)]
    V = np.concatenate([P[0], P[1][:, -2:0:-1]], 1)
    n, m = V.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    A, B_ = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
    return V.reshape(-1, 3).astype(np.float32), np.stack([A, B_, B_ + m, A + m], 1).astype(np.int32)


def fins():
    out = {}
    for y in (1, -1):
        n = 'L' if y > 0 else 'R'
        v, f = fin((1.40, .37, -.30), (.10, .90, -.40), 1.12, .56, .13, .62, .050, curl=-.10, seed=4)
        out['pectoral' + n] = (v * [1, y, 1], f if y > 0 else f[:, ::-1])
        v, f = fin((2.78, .13, -.28), (.25, .55, -.75), .24, .24, .07, .13, .022, seed=5)
        out['pelvic' + n] = (v * [1, y, 1], f if y > 0 else f[:, ::-1])
    out['dorsal'] = fin((1.78, 0, .44), (.0, 0, 1), .56, .58, .10, .44, .055, seed=6)
    out['dorsal2'] = fin((3.42, 0, .185), (0, 0, 1), .085, .11, .05, .07, .012, seed=7)
    out['anal'] = fin((3.50, 0, -.165), (0, 0, -1), .085, .11, .05, .07, .012, seed=8)
    out['tail'] = tail()
    return out


if __name__ == '__main__':
    v, f = mesh()
    xj, zj = close(v[:, 0], v[:, 2])
    up = np.abs(smax(trunk(v[:, 0], v[:, 1], v[:, 2]), np.minimum(lip(v[:, 0]) - v[:, 2], HX - v[:, 0]), .016))
    # Jaw weight: full on the lower jaw, easing off across the cheek so the skin stretches.
    ang = np.arctan2(-(v[:, 2] - HZ), HX - v[:, 0])
    w = np.clip((ang - np.radians(2)) / np.radians(26), 0, 1)
    w = w * w * (3 - 2 * w)
    behind = np.clip((HX + .16 - v[:, 0]) / .24, 0, 1)
    low = np.clip((-.10 - v[:, 2]) / .12, 0, 1)
    jaw = (np.where(v[:, 0] < HX - .02, w, 1.) * behind * behind * (3 - 2 * behind) * np.where(v[:, 0] < HX - .02, 1, low)).astype(np.float32)
    orig = v.copy()
    orig[:, 0] = v[:, 0] + (xj - v[:, 0]) * jaw
    orig[:, 2] = v[:, 2] + (zj - v[:, 2]) * jaw
    # Mouth lining: surface points that lie well inside the outer skin of either jaw.
    deep = np.minimum(np.where(jaw < .5, trunk(v[:, 0], v[:, 1], v[:, 2]), trunk(xj, v[:, 1], zj)), 9)
    arch = np.where(jaw < .5, plan(v[:, 0], v[:, 1]), plan(xj, v[:, 1]))
    lining = np.clip((-deep - .012) / .018, 0, 1).astype(np.float32) * (v[:, 0] < 2.2) * np.where(v[:, 0] < .74, np.clip((-arch - .012) / .02, 0, 1), 1)
    # Height above the upper lip or below the lower one, for the creases that follow the mouth.
    crease = np.where(jaw < .5, v[:, 2] - lip(v[:, 0]), lip(xj) - zj).astype(np.float32)
    pack = dict(v=v, f=f, jaw=jaw, orig=orig.astype(np.float32), lining=lining, crease=crease)
    for group, items in (('teeth', teeth()), ('gum', gums()), ('fin', fins())):
        for k, (a, b) in items.items():
            pack[f'{group}_{k}_v'], pack[f'{group}_{k}_f'] = a, b
    np.savez(OUT / 'shark.npz', **pack)
    print('body', len(v), 'verts', len(f), 'tris; length', round(float(np.ptp(v[:, 0])), 2), 'm; pieces', len([k for k in pack if k.endswith('_v')]))
