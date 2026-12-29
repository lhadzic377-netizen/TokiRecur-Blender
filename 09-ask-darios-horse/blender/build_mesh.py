"""Polygonise the implicit horse into an all-quad mesh. usage: build_mesh.py out.npz [scale]"""
import sys
import time
from multiprocessing import Pool

import numpy as np

import horse_field as H


def axis(bands):
    out = [bands[0][0]]
    for a, b, h in bands:
        n = max(1, int(round((b - a) / h)))
        out += list(np.linspace(a, b, n + 1)[1:])
    return np.array(out)


def run(chunk):
    return H.field(chunk)


def run_grad(chunk):
    return H.gradient(chunk)


def pmap(pool, fn, P, n=60000):
    return np.concatenate(pool.map(fn, [P[i:i + n] for i in range(0, len(P), n)], chunksize=1))


def main(out, s=1.0):
    t0 = time.time()
    xs = axis([(0, .02, .0022 * s), (.02, .125, .0018 * s), (.125, .34, .0050 * s)])
    xs = np.concatenate([-xs[1:][::-1], xs])
    fs = axis([(-.98, .60, .0052 * s), (.60, .84, .0036 * s), (.84, 1.44, .0019 * s)])
    zs = axis([(-.02, .13, .0042 * s), (.13, 1.44, .0052 * s), (1.44, 2.24, .0019 * s)])
    half = len(xs) // 2
    xh = xs[half - 1:]
    nx, nf, nz = len(xh), len(fs), len(zs)
    B = 12
    with Pool(28) as pool:
        # classify blocks from their centres, then evaluate only the ones near the surface
        def blocks(n):
            return np.arange(0, n - 1, B)
        bi, bj, bk = np.meshgrid(blocks(nx), blocks(nf), blocks(nz), indexing="ij")
        bi, bj, bk = bi.ravel(), bj.ravel(), bk.ravel()
        lo = np.stack([xh[bi], fs[bj], zs[bk]], 1)
        hi = np.stack([xh[np.minimum(bi + B, nx - 1)], fs[np.minimum(bj + B, nf - 1)], zs[np.minimum(bk + B, nz - 1)]], 1)
        c = pmap(pool, run, (lo + hi) / 2)
        rad = np.linalg.norm(hi - lo, axis=1) / 2
        keep = np.abs(c) < rad * 1.9 + .02
        grid = np.full((nx, nf, nz), 1.0, np.float32)
        for a, b, k, v in zip(bi[~keep], bj[~keep], bk[~keep], c[~keep]):
            grid[a:a + B + 1, b:b + B + 1, k:k + B + 1] = v
        mask = np.zeros(grid.shape, bool)
        for a, b, k in zip(bi[keep], bj[keep], bk[keep]):
            mask[a:a + B + 1, b:b + B + 1, k:k + B + 1] = True
        idx = np.argwhere(mask)
        grid[mask] = pmap(pool, run, np.stack([xh[idx[:, 0]], fs[idx[:, 1]], zs[idx[:, 2]]], 1))
        print("evaluated", len(idx), "of", grid.size, round(time.time() - t0, 1), "s", flush=True)
        G = np.concatenate([grid[2:][::-1], grid[1:]], 0)          # mirror about x = 0
        X = np.concatenate([-xh[2:][::-1], xh[1:]])
        V, F = surface_nets(G, X, fs, zs)
        V, F = biggest_component(V, F)
        print("nets", len(V), len(F), round(time.time() - t0, 1), "s", flush=True)
        # relax along the surface, then project back onto it
        for it in range(3):
            V = V + .5 * (vertex_average(V, F) - V)
            d = pmap(pool, run, V)
            g = pmap(pool, run_grad, V, 20000)
            n2 = np.maximum(np.sum(g * g, 1), .15)
            step = (d / n2)[:, None] * g
            l = np.linalg.norm(step, axis=1)[:, None]
            V = V - step * np.minimum(1, .004 / np.maximum(l, 1e-9))
        print("projected, mean |d|", float(np.abs(pmap(pool, run, V)).mean()), round(time.time() - t0, 1), "s")
    np.savez(out, V=V.astype(np.float32), F=F.astype(np.int32))


def vertex_average(V, F):
    acc = np.zeros_like(V)
    cnt = np.zeros(len(V))
    for a in range(4):
        for b in ((a + 1) % 4, (a + 3) % 4):
            for i in range(3):
                acc[:, i] += np.bincount(F[:, a], V[F[:, b], i], len(V))
            cnt += np.bincount(F[:, a], minlength=len(V))
    return acc / np.maximum(cnt, 1)[:, None]


def surface_nets(G, X, Y, Z):
    ins = G < 0
    nx, ny, nz = G.shape
    c = np.zeros((nx - 1, ny - 1, nz - 1), np.int8)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                c += ins[i:nx - 1 + i, j:ny - 1 + j, k:nz - 1 + k]
    act = np.argwhere((c > 0) & (c < 8))
    vid = np.full(c.shape, -1, np.int32)
    vid[tuple(act.T)] = np.arange(len(act))
    acc = np.zeros((len(act), 3))
    cnt = np.zeros(len(act))
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    ax = (X, Y, Z)
    for a in corners:
        for d in range(3):
            if a[d]:
                continue
            b = list(a)
            b[d] = 1
            ia, ib = act + np.array(a), act + np.array(b)
            ga, gb = G[tuple(ia.T)], G[tuple(ib.T)]
            m = (ga < 0) != (gb < 0)
            t = (ga[m] / (ga[m] - gb[m]))[:, None]
            pa = np.stack([ax[q][ia[m, q]] for q in range(3)], 1)
            pb = np.stack([ax[q][ib[m, q]] for q in range(3)], 1)
            acc[m] += pa + t * (pb - pa)
            cnt[m] += 1
    V = acc / cnt[:, None]
    faces = []
    for d in range(3):
        o1, o2 = [(1, 2), (2, 0), (0, 1)][d]
        sl = [slice(1, n - 1) for n in G.shape]
        s0, s1 = list(sl), list(sl)
        s0[d], s1[d] = slice(0, G.shape[d] - 1), slice(1, G.shape[d])
        A, Bb = ins[tuple(s0)], ins[tuple(s1)]
        e = np.argwhere(A != Bb)
        flip = A[tuple(e.T)]
        e = e + np.array([0 if q == d else 1 for q in range(3)])
        q = []
        for (u, v) in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            o = np.zeros(3, int)
            o[o1], o[o2] = u, v
            q.append(vid[tuple((e + o).T)])
        q = np.stack(q, 1)
        q[~flip] = q[~flip][:, ::-1]
        faces.append(q)
    return V, np.concatenate(faces)


def biggest_component(V, F):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    i = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
    j = np.concatenate([F[:, 1], F[:, 2], F[:, 3]])
    n, lab = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (len(V), len(V))), False)
    keep = lab == np.argmax(np.bincount(lab))
    m = np.cumsum(keep) - 1
    f = keep[F[:, 0]]
    print("components", n)
    return V[keep], m[F[f]]


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
