"""Bake coat colour, tangent-space normals and occlusion/roughness from the implicit sculpt.

usage: bake.py normals   -> cache/web_normals.npz (vertex normals, skin weights, blink shape)
       bake.py maps      -> textures/*.png
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

import coat
import horse_field as H
from horse_field import smoothstep

OUT = "../textures/"


def nrm(v):
    return v / np.maximum(np.linalg.norm(v, axis=1), 1e-9)[:, None]


def grad_job(p):
    return H.gradient(p)


def pmap(pool, fn, items, n):
    size = len(items[0])
    chunks = [tuple(a[i:i + n] for a in items) for i in range(0, size, n)]
    r = pool.starmap(fn, chunks, chunksize=1)
    return [np.concatenate(c) for c in zip(*r)] if isinstance(r[0], tuple) else np.concatenate(r)


# ---------------------------------------------------------------- rig weights
BONES = ["body", "neck1", "neck2", "neck3", "head", "ear_L", "ear_R", "tail1", "tail2", "tail3"]
NECK = np.array([[.42, 1.38], [.60, 1.60], [.745, 1.78], [.875, 1.935]])
TAIL = np.array([[-.845, 1.425], [-.915, 1.20], [-.945, .95], [-.955, .66]])


def skin_weights(p):
    x, f, z = p.T
    X = np.abs(x)
    W = np.zeros((len(p), len(BONES)))
    seg = np.linalg.norm(np.diff(NECK, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    # arc position along the neck, extended to both sides
    q = np.stack([f, z], 1)
    best, s = np.full(len(p), 1e9), np.zeros(len(p))
    for i in range(3):
        a, b = NECK[i], NECK[i + 1]
        t = (q - a) @ (b - a) / seg[i] ** 2
        tc = np.clip(t, 0 if i else -2, 1 if i < 2 else 2)
        d = np.linalg.norm(q - a - tc[:, None] * (b - a), axis=1)
        m = d < best
        best[m], s[m] = d[m], (cum[i] + tc * seg[i])[m]
    b1 = smoothstep(cum[0] - .17, cum[0] + .17, s)
    b2 = smoothstep(cum[1] - .13, cum[1] + .13, s)
    b3 = smoothstep(cum[2] - .12, cum[2] + .12, s)
    chest = smoothstep(1.02, 1.36, z + .25 * (f - .45))
    b1 = b1 * chest
    b2, b3 = b2 * chest, b3 * chest
    W[:, 0], W[:, 1], W[:, 2], W[:, 3] = 1 - b1, b1 - b2 * b1, b1 * b2 * (1 - b3), b1 * b2 * b3
    # head: whichever surface owns the point
    _, u, v = H.to_head(p)
    far = (f < .60) | (z < 1.38)
    dn = np.full(len(p), -1.0)
    m = ~far
    if m.any():
        dn[m] = H.neck_loft.eval(x[m], f[m], z[m]) - H.head_loft.eval(x[m], u[m], v[m])
    h = np.maximum(smoothstep(-.035, .060, dn), smoothstep(.03, .10, u) * smoothstep(-.30, -.22, v)) * m
    top = smoothstep(-.10, .02, u) * smoothstep(-.12, -.03, v) * m        # poll region follows the skull
    h = np.maximum(h, top)
    W *= (1 - h)[:, None]
    W[:, 4] = h
    t, hh, s2, o = H.ear_coords(X, p)
    e = smoothstep(-.06, .16, t) * (np.hypot(s2, o) < .075) * m
    W *= (1 - e)[:, None]
    W[:, 5], W[:, 6] = e * (x > 0), e * (x <= 0)
    return W


def lid_edges(a):
    t = np.where(a > 0, a / .0262, a / .0225)
    e = np.clip(1 - np.abs(t) ** 2.1, 0, 1)
    return .0148 * e, -.0104 * e - .0016 * np.clip(t, 0, 1)


def blink_angle(p):
    """Rotation about the eye's long axis that closes the lids, per point."""
    a, b, n = H.eye_coords(np.abs(p[:, 0]), p)
    r = np.sqrt(b * b + n * n)
    dist = np.sqrt(a * a + r * r)
    phi = np.arctan2(b, n)
    up, lo = lid_edges(a)
    R = np.sqrt(np.maximum((H.EYE_R + .002) ** 2 - a * a, 1e-6))
    pu, pl = np.arcsin(np.clip(up / R, -1, 1)), np.arcsin(np.clip(lo / R, -1, 1))
    shut = pl * .62
    side = smoothstep(.0315, .0245, np.abs(a - .0018))
    fall = smoothstep(.052, .034, dist)
    upper = phi > (pu * .55 + pl * .45)
    tu = np.clip((phi - pu) / .95, 0, 1)
    tl = np.clip((pl - phi) / .60, 0, 1)
    d = np.where(upper, (shut - pu) * (1 - smoothstep(0, 1, tu)), (shut - pl) * (1 - smoothstep(0, 1, tl)))
    return d * side * fall * (n > -.004), a, b, n


def blink_shape(p):
    d, a, b, n = blink_angle(p)
    r = np.sqrt(b * b + n * n)
    phi = np.arctan2(b, n) + d
    rn = np.maximum(r, np.sqrt(np.maximum((H.EYE_R + .0019) ** 2 - a * a, 1e-6))) * (np.abs(d) > 1e-5) + r * (np.abs(d) <= 1e-5)
    db, dn = rn * np.sin(phi) - b, rn * np.cos(phi) - n
    off = db[:, None] * H.EYE_B + dn[:, None] * H.EYE_N
    off[:, 0] *= np.where(p[:, 0] < 0, -1, 1)
    return off


def normals(pool):
    d = np.load("cache/web.npz")
    V = d["V"].astype(float)
    N = nrm(pmap(pool, grad_job, (V,), 8000))
    W = pmap(pool, skin_weights, (V,), 8000)
    B = blink_shape(V)
    np.savez("cache/web_normals.npz", N=N.astype(np.float32), W=W.astype(np.float32), B=B.astype(np.float32))
    print("weights", W.sum(1).min(), W.sum(1).max(), "blink verts", int((np.abs(B).max(1) > 1e-4).sum()), "max", np.abs(B).max())


# ------------------------------------------------------------------- rasteriser
@njit(cache=True)
def raster(uv, size):
    tri = np.full((size, size), -1, np.int32)
    bar = np.zeros((size, size, 2), np.float32)
    for t in range(uv.shape[0]):
        x0, y0 = uv[t, 0, 0] * size - .5, uv[t, 0, 1] * size - .5
        x1, y1 = uv[t, 1, 0] * size - .5, uv[t, 1, 1] * size - .5
        x2, y2 = uv[t, 2, 0] * size - .5, uv[t, 2, 1] * size - .5
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(det) < 1e-9:
            continue
        for y in range(max(0, int(np.floor(min(y0, y1, y2)))), min(size - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
            for x in range(max(0, int(np.floor(min(x0, x1, x2)))), min(size - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                b1 = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / det
                b2 = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / det
                if b1 >= -1e-4 and b2 >= -1e-4 and b1 + b2 <= 1.0001:
                    tri[y, x] = t
                    bar[y, x, 0], bar[y, x, 1] = b1, b2
    return tri, bar


def texel(P, N, T, S):
    g = H.gradient(P)
    d = H.field(P)
    l2 = np.maximum((g * g).sum(1), .2)
    st = np.clip(d / l2, -.004, .004)
    P = P - st[:, None] * g
    g = nrm(H.gradient(P, 2.5e-4))
    c, rough, ao = coat.coat(P, g)
    # fur and pore relief tilts the sculpt normal
    h = 1.6e-4
    mg = np.empty_like(P)
    for i in range(3):
        o = np.zeros(3)
        o[i] = h
        mg[:, i] = (coat.micro(P + o) - coat.micro(P - o)) / (2 * h)
    mg -= (mg * g).sum(1)[:, None] * g
    n = nrm(g - np.clip(mg, -.6, .6))
    N = nrm(N)
    T = nrm(T - (T * N).sum(1)[:, None] * N)
    # model space (x, f, z) is a mirrored copy of Blender space, so the frame is built there
    flip = np.array([1, -1, 1])
    Nb, Tb, nb = N * flip, T * flip, n * flip
    B = np.cross(Nb, Tb) * S[:, None]
    ts = np.stack([(nb * Tb).sum(1), (nb * B).sum(1), (nb * Nb).sum(1)], 1)
    ts[:, 2] = np.maximum(ts[:, 2], .08)
    ts = nrm(ts)
    return c.astype(np.float32), rough.astype(np.float32), ao.astype(np.float32), ts.astype(np.float32)


def maps(pool):
    os.makedirs(OUT, exist_ok=True)
    d, tn = np.load("cache/web.npz"), np.load("cache/web_tangents.npz")
    V, F, UV, M = d["V"].astype(float), d["F"], d["UV"], d["M"]
    T, S, N = tn["T"].reshape(-1, 3, 3).astype(float), tn["S"].reshape(-1, 3), tn["N"].reshape(-1, 3, 3).astype(float)
    flip = np.array([1, -1, 1])
    T, N = T * flip, N * flip
    for k, name, size in ((0, "head", 4096), (1, "body", 2048)):
        t0 = time.time()
        sel = np.nonzero(M == k)[0]
        tri, bar = raster(UV[sel], size)
        ys, xs = np.nonzero(tri >= 0)
        t = sel[tri[ys, xs]]
        b = bar[ys, xs].astype(float)
        w = np.stack([1 - b[:, 0] - b[:, 1], b[:, 0], b[:, 1]], 1)

        def lerp(A):
            return (A * w[:, :, None]).sum(1)
        c, r, a, n = pmap(pool, texel, (lerp(V[F[t]]), lerp(N[t]), lerp(T[t]), S[t, 0].astype(float)), 20000)
        idx = distance_transform_edt(tri < 0, return_distances=False, return_indices=True)

        def image(vals, fill):
            im = np.full((size, size, vals.shape[1]), fill, np.float32)
            im[ys, xs] = vals
            return im[idx[0], idx[1]][::-1]
        srgb = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055)
        Image.fromarray((np.clip(image(srgb, .3), 0, 1) * 255 + .5).astype(np.uint8)).save(OUT + f"{name}_color.png")
        Image.fromarray((np.clip(image(n * .5 + .5, .5), 0, 1) * 255 + .5).astype(np.uint8)).save(OUT + f"{name}_normal.png")
        orm = np.stack([a, r, np.zeros_like(a)], 1)
        Image.fromarray((np.clip(image(orm, .5), 0, 1) * 255 + .5).astype(np.uint8)).save(OUT + f"{name}_orm.png")
        print(name, size, len(t), "texels", round(time.time() - t0, 1), "s, mean tangent z", n[:, 2].mean(), "ao", a.mean(), flush=True)


if __name__ == "__main__":
    with Pool(28) as pool:
        {"normals": normals, "maps": maps}[sys.argv[1]](pool)
