"""Grow mane, forelock, tail, ear hair, lashes and whiskers over the sculpt, as tapered ribbons."""
import numpy as np
from multiprocessing import Pool

import coat
import horse_field as H
from bake import BONES, TAIL, blink_angle, skin_weights
from horse_field import smoothstep

rng = np.random.default_rng(11)
UP = np.array([0, 0, 1.0])


def nrm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def push(args):
    p, off = args
    for _ in range(2):
        d = H.field(p)
        m = d < off
        if not m.any():
            break
        g = nrm(H.gradient(p[m]))
        p[m] += g * np.minimum((off - d)[m], .02)[:, None]
    return p


def collide(pool, p, off):
    n = 1500
    return np.concatenate(pool.map(push, [(p[i:i + n].copy(), off[i:i + n]) for i in range(0, len(p), n)]))


def to_surface(pool, p):
    for _ in range(4):
        d = H.field(p)
        g = H.gradient(p)
        p = p - (d / np.maximum((g * g).sum(1), .2))[:, None] * g
    return p


def grow(pool, roots, dirs, length, steps, grav, offset, curl, seed, pull=None, stiff=.80):
    """March every guide outwards, bending under gravity and sliding over the body."""
    n = len(roots)
    P = np.empty((n, steps + 1, 3))
    P[0:, 0] = roots
    d = nrm(dirs)
    h = (length / steps)[:, None]
    for i in range(steps):
        t = i / steps
        p = P[:, i]
        w = np.stack([coat.fbm(p, .07, 2, seed=seed + k * 9.7) - .5 for k in range(3)], 1)
        g = grav if pull is None else pull(p, t, grav)
        d = nrm(stiff * d + (1 - stiff) * g + curl * w)
        q = collide(pool, p + d * h, offset * (.35 + .65 * min(1, 3 * t)))
        d = nrm(.35 * d + .65 * nrm(q - p))
        P[:, i + 1] = q
    return P


def smooth(P, k=2):
    for _ in range(k):
        P[:, 1:-1] = .25 * P[:, :-2] + .5 * P[:, 1:-1] + .25 * P[:, 2:]
    return P


def clump(G, per, spread, frizz, wav=0.0):
    """Children follow a guide: loose at the root, drawn together at the tip."""
    n, s, _ = G.shape
    t = np.linspace(0, 1, s)[None, :, None]
    G = np.repeat(G, per, 0)
    T = nrm(np.gradient(G, axis=1))
    A = nrm(np.cross(T, np.array([.31, .2, .93])))
    B = np.cross(T, A)
    m = len(G)
    ang, rad = rng.random(m) * 2 * np.pi, np.sqrt(rng.random(m))
    a, b = (rad * np.cos(ang))[:, None, None], (rad * np.sin(ang))[:, None, None]
    prof = spread * (.80 + .5 * np.sin(np.pi * t) - .55 * t)
    P = G + (a * A + b * B * .55) * prof
    ph = rng.random((m, 1, 1)) * 6.28
    fr = rng.uniform(3, 9, (m, 1, 1))
    P = P + frizz * t * (np.sin(fr * t * 3 + ph) * A * rng.normal(size=(m, 1, 1)) + np.cos(fr * t * 2.4 + ph) * B * rng.normal(size=(m, 1, 1)))
    # uneven tips
    cut = rng.uniform(.70, 1.0, m)
    ts = np.linspace(0, 1, s)
    x = ts[None] * cut[:, None] * (s - 1)
    i = np.clip(x.astype(int), 0, s - 2)
    f = (x - i)[..., None]
    r = np.arange(m)[:, None]
    return P[r, i] * (1 - f) + P[r, i + 1] * f


def ribbons(P, width, normal_hint, flat=.55, root=.65):
    """Camera-agnostic tapered strips: two verts per ring, bent normals so strands catch light separately."""
    n, s, _ = P.shape
    T = nrm(np.gradient(P, axis=1))
    N = nrm(normal_hint - (normal_hint * T).sum(-1, keepdims=True) * T)
    S = np.cross(T, N)
    roll = rng.normal(0, .55, (n, 1, 1))
    S2 = nrm(S * np.cos(roll) + N * np.sin(roll))
    N2 = nrm(np.cross(S2, T))
    N2 = N2 * np.sign((N2 * N).sum(-1, keepdims=True) + 1e-9)
    t = np.linspace(0, 1, s)[None, :, None]
    prof = np.clip(root + (1 - root) * np.minimum(1, t * 6), 0, 1) * np.clip((1 - t) / .45, 0.04, 1) ** .8
    w = width[:, None, None] * prof * .5
    L, R = P - S2 * w, P + S2 * w
    V = np.stack([L, R], 2).reshape(-1, 3)
    nl, nr = nrm(N2 - S2 * flat), nrm(N2 + S2 * flat)
    NN = np.stack([nl, nr], 2).reshape(-1, 3)
    base = np.arange(n)[:, None] * s * 2 + np.arange(s - 1)[None] * 2
    base = base.ravel()
    F = np.concatenate([np.stack([base, base + 1, base + 3], 1), np.stack([base, base + 3, base + 2], 1)])
    return V, F, NN


def outward(P):
    q = P.reshape(-1, 3)
    return nrm(H.gradient(q, 1e-3)).reshape(P.shape)


def strand_colour(n, s, dark, light, tipw=.5):
    k = rng.beta(1.6, 4.5, n)[:, None, None]
    t = np.linspace(0, 1, s)[None, :, None]
    c = dark + (light - dark) * np.clip(k + tipw * t ** 2 * k * 2, 0, 1)
    c = c * (.55 + .45 * np.minimum(1, t * 5))
    return np.repeat(c.reshape(-1, 3), 2, 0)


def pack(parts):
    V, F, N, C, W, B = [], [], [], [], [], []
    o = 0
    for v, f, n, c, w, b in parts:
        V.append(v), F.append(f + o), N.append(n), C.append(c), W.append(w), B.append(b)
        o += len(v)
    return [np.concatenate(a) for a in (V, F, N, C, W, B)]


DARK, LIGHT = coat.srgb(15, 12, 12), coat.srgb(58, 40, 32)


def root_weights(P, extra=None):
    """Hair follows the skin under its root, easing onto the skin below it as it drops."""
    n, s, _ = P.shape
    w0 = skin_weights(P[:, 0])
    w0[:, 4] += w0[:, 5] + w0[:, 6]
    w0[:, 5:7] = 0
    return np.repeat(np.repeat(w0, s, 0), 2, 0)


def mane(pool):
    ts = np.linspace(0, 1, 900)
    # crest line: march down from above onto the topline between withers and poll
    f = .365 + (.905 - .365) * ts
    p = np.stack([np.zeros_like(f), f, np.full_like(f, 2.25)], 1)
    for _ in range(60):
        p[:, 2] -= np.clip(H.field(p), -.02, .05) * .8
    n = 330
    i = np.clip((rng.random(n) ** .92 * 899).astype(int), 0, 899)
    r = p[i].copy()
    r[:, 0] += rng.uniform(-.014, .018, n)
    r = to_surface(pool, r)
    rel = i / 899
    g = nrm(H.gradient(r))
    d = g * .9 + np.array([.75, 0, .10]) + rng.normal(0, .16, (n, 3))
    d[:, 1] += rng.normal(.10, .18, n)
    L = np.interp(rel, [0, .15, .5, .85, 1], [.16, .26, .34, .34, .28]) * rng.uniform(.70, 1.14, n)
    off = rng.uniform(.004, .022, n)
    grav = nrm(np.array([.10, .16, -1.0]))
    G = smooth(grow(pool, r, d, L, 14, grav, off, .34, 1.0, stiff=.70), 2)
    # a few locks fall on the far side
    m = 60
    i = rng.integers(350, 899, m)
    r = p[i].copy()
    r[:, 0] -= rng.uniform(.004, .018, m)
    r = to_surface(pool, r)
    d = nrm(H.gradient(r)) * .9 + np.array([-.8, .1, .1]) + rng.normal(0, .2, (m, 3))
    G2 = smooth(grow(pool, r, d, rng.uniform(.14, .26, m), 14, nrm(np.array([-.1, .1, -1.0])), rng.uniform(.004, .014, m), .34, 4.0, stiff=.70), 2)
    out = []
    for g_, per, spread, wid in ((G, 15, .0135, .0024), (G2, 12, .0120, .0024)):
        P = clump(g_, per, spread, .0045)
        s = P.shape[1]
        P = collide(pool, P.reshape(-1, 3), np.full(P.shape[0] * s, .0022)).reshape(P.shape)
        v, fc, nn = ribbons(P, rng.uniform(.7, 1.35, len(P)) * wid, outward(P))
        out.append((v, fc, nn, strand_colour(len(P), s, DARK, LIGHT), root_weights(P), np.zeros_like(v)))
    return out


def forelock(pool):
    n = 74
    u, x = rng.uniform(-.052, .012, n), rng.normal(.0, .019, n)
    r = to_surface(pool, np.array([H.head_point(a, b, .03) for a, b in zip(x, u)]))
    side = np.where(rng.random(n) < .62, 1.0, -1.0)
    out_x = side * rng.uniform(.10, .62, n)
    d = np.array([H.head_dir(a * .6, .95, .55) for a in out_x]) + rng.normal(0, .08, (n, 3))
    down = np.array([H.head_dir(a, 1.0, -.10) for a in out_x])
    L = rng.uniform(.115, .215, n)

    def pull(p, t, g):
        return nrm(down * .75 + np.array([0, .05, -1.0]) * .5)
    G = smooth(grow(pool, r, d, L, 16, None, rng.uniform(.003, .012, n), .30, 7.0, pull=pull, stiff=.72), 2)
    P = clump(G, 16, .0085, .0040)
    s = P.shape[1]
    P = collide(pool, P.reshape(-1, 3), np.full(P.shape[0] * s, .0020)).reshape(P.shape)
    v, f, nn = ribbons(P, rng.uniform(.7, 1.3, len(P)) * .0018, outward(P))
    w = np.zeros((len(v), len(BONES)))
    w[:, 4] = 1
    return [(v, f, nn, strand_colour(len(P), s, DARK, LIGHT), w, np.zeros_like(v))]


def tail(pool):
    n = 120
    a = rng.uniform(0, 2 * np.pi, n)
    k = np.sqrt(rng.random(n))
    r = np.stack([.034 * k * np.cos(a), -.822 - .030 * rng.random(n), 1.435 - .10 * rng.random(n)], 1)
    r = to_surface(pool, r)
    d = np.stack([r[:, 0] * 4, np.full(n, -1.0), rng.uniform(-.1, .5, n)], 1)

    def pull(p, t, g):
        axis_f = np.interp(p[:, 2], TAIL[::-1, 1], TAIL[::-1, 0])
        back = np.stack([-p[:, 0] * .9, (axis_f - p[:, 1]) * 3.5, np.full(len(p), -1.0)], 1)
        return nrm(back)
    G = smooth(grow(pool, r, d, rng.uniform(.62, .95, n), 26, None, rng.uniform(.004, .02, n), .20, 13.0, pull=pull, stiff=.62), 2)
    P = clump(G, 14, .034, .018)
    s = P.shape[1]
    v, f, nn = ribbons(P, rng.uniform(.7, 1.3, len(P)) * .0040, nrm(P - np.stack([np.zeros(P.shape[:2]), np.interp(P[..., 2], TAIL[::-1, 1], TAIL[::-1, 0]), P[..., 2]], -1)))
    z = v[:, 2]
    w = np.zeros((len(v), len(BONES)))
    b1 = smoothstep(1.47, 1.36, z)
    b2 = smoothstep(1.30, 1.10, z)
    b3 = smoothstep(1.06, .84, z)
    w[:, 0], w[:, 7], w[:, 8], w[:, 9] = 1 - b1, b1 * (1 - b2), b1 * b2 * (1 - b3), b1 * b2 * b3
    return [(v, f, nn, strand_colour(len(P), s, DARK, LIGHT), w, np.zeros_like(v))]


def ear_hair(pool):
    out = []
    for sx in (1, -1):
        n = 420
        t = rng.beta(1.5, 1.9, n) * .80 + .02
        side = rng.choice([-1, 1], n) * rng.uniform(.45, .93, n)
        w = H.ear_w(t)
        s = side * w
        o = .80 * w * np.sqrt(np.clip(1 - side ** 2, 0, 1)) * -.2 + .30 * w * np.abs(side)
        s0 = s - .020 * t ** 2.4
        o0 = o + .010 * t ** 2
        r = H.EAR_BASE + (t * H.EAR_L)[:, None] * H.EAR_H + s0[:, None] * H.EAR_S + o0[:, None] * H.EAR_O
        r = to_surface(pool, r)
        d = H.EAR_H * .85 + H.EAR_O * .42 - (np.sign(side) * .75)[:, None] * H.EAR_S + rng.normal(0, .16, (n, 3))
        L = rng.uniform(.016, .036, n) * (1 - .45 * t)
        q = np.linspace(0, 1, 6)[None, :, None]
        d = nrm(d)
        bend = H.EAR_H * .4 + H.EAR_O * .2
        P = r[:, None] + L[:, None, None] * (d[:, None] * q + bend * q ** 2 * .5)
        if sx < 0:
            P = P * np.array([-1, 1, 1])
        v, f, nn = ribbons(P, np.full(n, .0009), np.broadcast_to(H.EAR_O * np.array([sx, 1, 1]), P.shape).copy())
        w = np.zeros((len(v), len(BONES)))
        w[:, 5 if sx > 0 else 6] = 1
        out.append((v, f, nn, strand_colour(n, 6, coat.srgb(44, 30, 25), coat.srgb(126, 94, 72)), w, np.zeros_like(v)))
    return out


def lashes(pool):
    out = []
    for sx in (1, -1):
        n = 90
        a = rng.uniform(-.0185, .0195, n)
        tt = np.where(a > 0, a / .0262, a / .0225)
        b = .0148 * (1 - np.abs(tt) ** 2.1) + .0014
        rn = np.sqrt(np.maximum((H.EYE_R + .0036) ** 2 - a * a - b * b, 1e-6))
        r = H.EYE_C + a[:, None] * H.EYE_A + b[:, None] * H.EYE_B + rn[:, None] * H.EYE_N
        L = rng.uniform(.013, .021, n) * (1 - .35 * np.abs(tt))
        q = np.linspace(0, 1, 6)[None, :, None]
        d = nrm(H.EYE_N * .95 - H.EYE_B * .28 - H.EYE_A * .22 + rng.normal(0, .07, (n, 3)) + (a * 9)[:, None] * H.EYE_A)
        P = r[:, None] + L[:, None, None] * (d[:, None] * q + H.EYE_B * .42 * q ** 2 - H.EYE_A * .15 * q ** 2)
        ang = blink_angle(r)[0]
        X = P - H.EYE_C
        ca, cb, cn = X @ H.EYE_A, X @ H.EYE_B, X @ H.EYE_N
        c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
        Q = H.EYE_C + ca[..., None] * H.EYE_A + (cb * c + cn * s)[..., None] * H.EYE_B + (cn * c - cb * s)[..., None] * H.EYE_N
        D = np.repeat((Q - P).reshape(-1, 3), 2, 0)
        if sx < 0:
            P, D = P * np.array([-1, 1, 1]), D * np.array([-1, 1, 1])
        v, f, nn = ribbons(P, np.full(n, .00062), np.broadcast_to(UP, P.shape).copy())
        w = np.zeros((len(v), len(BONES)))
        w[:, 4] = 1
        out.append((v, f, nn, np.tile(coat.srgb(14, 11, 10), (len(v), 1)), w, D))
    return out


def whiskers(pool):
    n = 130
    u = np.concatenate([rng.uniform(.53, .635, 95), rng.uniform(.50, .60, 35)])
    v = np.concatenate([rng.uniform(-.105, -.060, 95), rng.uniform(-.165, -.135, 35)])
    x = rng.choice([-1, 1], n) * rng.uniform(.012, .055, n)
    r = to_surface(pool, np.array([H.head_point(a, b, c) for a, b, c in zip(x, u, v)]))
    na, nb, _ = H.nostril_coords(np.abs(r[:, 0]), r)
    r = r[(na / .031) ** 2 + (nb / .022) ** 2 > 1]
    n = len(r)
    g = nrm(H.gradient(r))
    L = rng.uniform(.018, .052, n)
    q = np.linspace(0, 1, 7)[None, :, None]
    d = nrm(g + rng.normal(0, .22, (n, 3)) + np.array([0, .1, -.25]))
    P = r[:, None] + L[:, None, None] * (d[:, None] * q + np.array([0, 0, -.35]) * q ** 2)
    vv, f, nn = ribbons(P, np.full(n, .00042), np.broadcast_to(UP, P.shape).copy())
    w = np.zeros((len(vv), len(BONES)))
    w[:, 4] = 1
    return [(vv, f, nn, np.tile(coat.srgb(40, 32, 30), (len(vv), 1)), w, np.zeros_like(vv))]


if __name__ == "__main__":
    with Pool(28) as pool:
        for name, parts in (("mane", mane(pool)), ("forelock", forelock(pool)), ("tail", tail(pool)),
                            ("fine", ear_hair(pool) + lashes(pool) + whiskers(pool))):
            V, F, N, C, W, B = pack(parts)
            np.savez(f"cache/hair_{name}.npz", V=V.astype(np.float32), F=F.astype(np.int32), N=N.astype(np.float32),
                     C=C.astype(np.float32), W=W.astype(np.float32), B=B.astype(np.float32))
            print(name, len(V), "verts", len(F), "tris")
