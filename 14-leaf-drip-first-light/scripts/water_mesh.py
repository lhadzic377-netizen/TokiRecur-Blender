"""Turns the solver output into one water mesh per video frame, with velocities for motion blur."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solve_water as sw
from leafgeo import N, PINCH, RATE, RING, bead_s, frame, sag, smooth, surface, sway

ROOT = Path(__file__).resolve().parents[1]
SEG = 88
FILL, MERGE_MS = 190.0, 14.0


def solve():
    left, critical = 2.6, 37.0
    for _ in range(3):   # the leftover of one cycle is the starting water of the next
        log, pinches = sw.simulate(left, critical, fill=FILL)
        tip = [b for b in log[-1][1] if b['tag'] == 'tip'][0]['vol'].sum()
        print('start', round(left, 4), 'leftover', round(tip, 4))
        if abs(tip - left) < .01:
            break
        left = float(tip)
    return log, pinches


log, pinches = solve()
times = np.array([t for t, _ in log])
tp = pinches[0][0]
snap_total = [sum(b['vol'].sum() for b in s) for t, s in log if t > FILL + MERGE_MS + 1]
json.dump(dict(pinch_ms=tp, pinches=pinches, volume_min=min(snap_total), volume_max=max(snap_total)),
          open(ROOT / 'maps' / 'water.json', 'w'), indent=1)
print('total volume from merge to end', min(snap_total), max(snap_total))

# Video frame (may be negative, before the loop point) to solver time.
free_start = PINCH - (tp - FILL - MERGE_MS) / RATE
fill_start, fill_end = -54.0, free_start - MERGE_MS / RATE
print('frames: fill from', fill_start, 'to', round(fill_end, 1), 'free from', round(free_start, 1))


def clock(k):
    if k >= fill_end:
        return tp + (k - PINCH) * RATE
    x = (k - fill_start) / (fill_end - fill_start)
    if x <= 0:
        return 0.0
    # Starts at rest and hands over at the free-running rate.
    end = RATE * (fill_end - fill_start) / FILL
    return FILL * ((3 - end) * x ** 2 + (end - 2) * x ** 3)


def profile(body, rings):
    """Outline (z, r) resampled by arc length, free of the slice steps that refraction would magnify."""
    z, vol = body['z'], body['vol']
    top = [[z[0], RING if body['pinned'] else 0.]]
    line = np.array(top + list(zip(.5 * (z[1:] + z[:-1]), np.sqrt(vol / np.pi / np.diff(z)))) + [[z[-1], 0.]])
    m = min(24, len(line) - 1)
    # Mirror across the axis at a closed end, continue straight on at the contact ring.
    low = line[-2:-2 - m:-1] * [1, -1]
    high = 2 * line[0] - line[m:0:-1] if body['pinned'] else line[m:0:-1] * [1, -1]
    path = np.concatenate([high, line, low])
    for _ in range(26):
        path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]
        if body['pinned']:
            path[m] = line[0]
    along = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(path, axis=0), axis=1), 1e-9))]
    curve = CubicSpline(along, path)
    a, b = along[m], along[m + len(line) - 1]
    p, r = curve(np.linspace(a, b, rings)).T
    r = np.maximum(r, 0)
    r[-1] = 0
    if not body['pinned']:
        r[0] = 0
    p = np.maximum.accumulate(p + np.arange(rings) * 1e-7)
    # Smoothing shaves a little off; restore the solver's volume exactly.
    want = vol.sum()
    have = np.pi / 3 * (np.diff(p) * (r[1:] ** 2 + r[1:] * r[:-1] + r[:-1] ** 2)).sum()
    gain = np.sqrt(want / have)
    fade = np.clip((p - p[0]) / .8, 0, 1) if body['pinned'] else 1.
    r = r * (1 + (gain - 1) * fade)
    v = PchipInterpolator(z, body['v'])(np.clip(p, z[0], z[-1]))
    return p, r, v, np.gradient(v, p)


def hang(b, count=4000, ds=.004):
    """Young-Laplace outline of a still hanging drop with apex curvature b: r, height above apex, volume."""
    c = sw.RHO * sw.GRAV / sw.GAMMA
    y, out = np.array([1e-6, 0., 0., 0.]), []
    rate_ = lambda q: np.array([np.cos(q[2]), np.sin(q[2]), 2 * b - c * q[1] - (np.sin(q[2]) / q[0] if q[0] > 1e-5 else b), np.pi * q[0] ** 2 * np.sin(q[2])])
    for _ in range(count):
        out.append(y)
        k1 = rate_(y); k2 = rate_(y + ds / 2 * k1)
        y = y + ds * k2
        if y[0] <= 1e-6 or y[1] > 7 or (len(out) > 50 and y[2] < 0):
            break
    return np.array(out)


def ring_cut(q, branch):
    """Index where the outline meets the contact ring: below (0) or above (1) its first bulge."""
    past = np.where(q[:, 2] >= np.pi / 2)[0]
    bulge = past[0] if len(past) else len(q) - 1
    if q[bulge, 0] < RING:
        return None
    if branch == 0:
        return int(np.argmax(q[:, 0] >= RING))
    above = np.where(q[bulge:, 0] <= RING)[0]
    return int(bulge + above[0]) if len(above) else None


def still_family():
    """Every still drop that can hang from the contact ring, small to large."""
    rows = []
    for branch, sweep in ((0, np.linspace(.20, 1.0, 160)), (1, np.linspace(1.0, .20, 320))):
        for b in sweep:
            q = hang(b)
            k = ring_cut(q, branch)
            if k is not None:
                rows.append((q[k, 3], b, branch))
    best = [rows[0]]
    for r in rows[1:]:
        if r[0] > best[-1][0]:
            best.append(r)
    return np.array(best)


FAMILY = still_family()
print('largest still drop (theory)', FAMILY[-1, 0].round(2), 'mm3; volume gaps', np.diff(FAMILY[:, 0]).max().round(3))


def still(volume, rings):
    volume = min(volume, FAMILY[-1, 0] * .9995)
    i = int(np.clip(np.searchsorted(FAMILY[:, 0], volume), 1, len(FAMILY) - 1))
    lo, hi, branch = FAMILY[i - 1, 1], FAMILY[i, 1], int(FAMILY[i, 2])

    def cut(b):
        q = hang(b)
        x = ring_cut(q, branch)
        return q[:x + 1] if x is not None else None
    if FAMILY[i - 1, 2] != branch:      # the hand-over at a half-sphere
        lo = hi
    a, b_ = cut(lo), cut(hi)
    t = (volume - a[-1, 3]) / (b_[-1, 3] - a[-1, 3]) if lo != hi else 0.
    q = cut(lo + (hi - lo) * float(np.clip(t, 0, 1)))[::-1]
    along = np.linspace(0, 1, len(q))
    u = np.linspace(0, 1, rings)
    p, r = np.interp(u, along, q[0, 1] - q[:, 1]), np.interp(u, along, q[:, 0])
    return p, r * (1 + (RING / r[0] - 1) * np.clip(1 - p / .5, 0, 1))


phi = np.arange(SEG) * 2 * np.pi / SEG
CP, SP = np.cos(phi), np.sin(phi)


def grid_faces(rows, base):
    i, k = np.meshgrid(np.arange(rows - 1), np.arange(SEG), indexing='ij')
    a, b = base + i * SEG + k, base + i * SEG + (k + 1) % SEG
    return np.stack([a, b, b + SEG, a + SEG], -1).reshape(-1, 4)


def smax(a, b, k):
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def sleeve_rings(k, slope):
    """Film climbing the leaf tip plus the sliding bead: (position, width, front, back)."""
    sb = bead_s(k)
    shrink = 1.0
    if sb is not None and k % N < 150 and k % N > fill_end:
        shrink = float(np.clip(1 - (k % N - fill_end) / (free_start - fill_end + 5), 0, 1)) ** .45
    top = 3.5
    joined = sb is not None and sb - 1.5 < top
    s = np.r_[np.linspace(0, 1.2, 22)[1:], np.linspace(1.2, top, 34)[1:]]
    bead = None
    if sb is not None and shrink > .02:
        b = sb + 1.55 * np.sin(np.linspace(-np.pi / 2, np.pi / 2, 54))
        if joined:
            s = np.unique(np.r_[s, b[b > .3]])
        else:
            bead = b

    def shape(s, with_bead, with_film=True):
        # Leaves the contact ring at the drop's own slope, then hollows into a thin climbing film.
        belly = RING + slope * s * np.exp(-(s / .42) ** 1.5)
        fall = lambda reach, p: np.clip(1 - np.clip(s / reach, 0, 1) ** 1.55, 0, 1) ** p
        A = belly * (.30 + .70 * fall(top * .97, 1.35)) * np.sqrt(np.clip((1 - s / top) * 9, 0, 1))
        F = belly * fall(top, 1.9)
        B = belly * fall(2.8, 2.6)
        if not with_film:
            A, F, B = 0 * s, 0 * s, 0 * s
        if with_bead:
            x = (s - sb) / 1.5
            x = np.where(x > 0, x * .86, x * 1.16)          # heavier at the leading edge
            d = np.sqrt(np.clip(1 - x * x, 0, 1))
            wob = 1 + .035 * np.sin(k * .55)
            ab, fb = .86 * d ** .8 * shrink / wob, 1.02 * d ** .8 * shrink * wob
            if with_film:
                A, F = smax(A, ab, .16) - .04 * (d == 0) * 0, smax(F, fb, .16)
            else:
                A, F = ab, fb
        return np.maximum(A, 0), np.maximum(F, 0), np.maximum(B, 0)
    out = [(s, *shape(s, joined and shrink > .02), True)]
    if bead is not None:
        out.append((bead, *shape(bead, True, False), False))
    return out


def place(s, A, F, B, joined, f):
    """Rings in leaf space, blended into the level circle where the drop hangs."""
    c, t, b, n = frame(s)
    front = SP[None] * np.where(SP > 0, 1, 0)[None] * F[:, None]
    back = SP[None] * np.where(SP < 0, 1, 0)[None] * B[:, None]
    q = -A[:, None] * CP[None]          # the across axis points to -x
    on = surface(np.repeat(s[:, None], SEG, 1), q)
    pts = sway(on + n[:, None] * (front + back + .012)[..., None], f)
    if joined:
        level = np.stack([A[:, None] * CP, -(np.where(SP > 0, F[:, None], B[:, None]) * SP), np.repeat(s[:, None], SEG, 1) * .97], -1)
        level[..., 2] += sag(f)
        w = smooth(s / 2.6)[:, None, None]
        pts = level * (1 - w) + pts * w
    return pts


def build(f):
    k = f if f < 180 else f - N
    t = clock(k) if f < 180 else clock(k)
    j = int(np.clip(np.searchsorted(times, t), 0, len(log) - 1))
    if f >= 180 and clock(k) == 0:
        j = len(log) - 1
    snap = log[j][1]
    rate = (clock(k + .5) - clock(k - .5)) * 30          # ms per second of video
    V, Vel, Fc, base = [], [], [], 0
    dsag = float(sag(f + .5) - sag(f - .5)) * 30
    for body in snap:
        if body['pinned']:
            p, r, v, dv = profile(body, 84)
            # Filling is slow enough to be still water; hand over to the solver as it lets go.
            calm = 1 - smooth((k - (fill_end - 2)) / (free_start - fill_end + 4)) if k < PINCH else smooth((f - 150) / 26)
            if k < 0:
                calm = 1.
            if calm > 0:
                ps, rs = still(body['vol'].sum(), 84)
                p, r = p * (1 - calm) + ps * calm, r * (1 - calm) + rs * calm
                v, dv = v * (1 - calm), dv * (1 - calm)
            z_off = float(sag(f))
            slope = -np.clip((r[4] - r[0]) / (p[4] - p[0]), -.8, .8)
            pts = np.stack([r[:, None] * CP, -r[:, None] * SP, np.repeat(-p[:, None], SEG, 1) + z_off], -1)
            vel = np.stack([-.5 * dv[:, None] * r[:, None] * CP * rate, .5 * dv[:, None] * r[:, None] * SP * rate,
                            np.repeat(-v[:, None] * rate + dsag, SEG, 1)], -1)
            rings_ = sleeve_rings(k, float(slope))
            s, A, F, B, _ = rings_[0]
            up = place(s, A, F, B, True, f)
            wv = np.zeros_like(up); wv[..., 2] = dsag
            pts, vel = np.concatenate([pts[::-1], up]), np.concatenate([vel[::-1], wv])
            V.append(pts.reshape(-1, 3)); Vel.append(vel.reshape(-1, 3)); Fc.append(grid_faces(len(pts), base)[:, ::-1]); base += pts.shape[0] * SEG
            for s, A, F, B, _ in rings_[1:]:
                pts = place(s, A, F, B, False, f)
                step = (bead_s(k + .5) or 0) - (bead_s(k - .5) or 0)
                _, tt, _, _ = frame(s)
                vel = np.repeat((tt * step * 30)[:, None], SEG, 1) + [0, 0, dsag]
                V.append(pts.reshape(-1, 3)); Vel.append(vel.reshape(-1, 3)); Fc.append(grid_faces(len(pts), base)[:, ::-1]); base += pts.shape[0] * SEG
        else:
            if body['z'][0] > 24:
                continue
            p, r, v, dv = profile(body, 120 if body['tag'] == 'drop' else 30)
            pts = np.stack([r[:, None] * CP, -r[:, None] * SP, np.repeat(-p[:, None], SEG, 1) + float(sag(PINCH))], -1)
            vel = np.stack([-.5 * dv[:, None] * r[:, None] * CP * rate, .5 * dv[:, None] * r[:, None] * SP * rate,
                            np.repeat(-v[:, None] * rate, SEG, 1)], -1)
            V.append(pts.reshape(-1, 3)); Vel.append(vel.reshape(-1, 3)); Fc.append(grid_faces(len(pts), base)); base += pts.shape[0] * SEG
    return np.concatenate(V), np.concatenate(Vel), np.concatenate(Fc)


pack, volumes = {}, []
for f in range(N):
    v, vel, fc = build(f)
    assert np.isfinite(v).all() and np.isfinite(vel).all(), f
    for a in np.split(np.arange(len(fc)), np.where(np.diff(fc[:, 0]) > 1.5 * SEG)[0] + 1):
        c = v[fc[a]] - v[fc[a]].mean((0, 1))
        inside = (np.einsum('ij,ij->i', c[:, 0], np.cross(c[:, 1], c[:, 2])) + np.einsum('ij,ij->i', c[:, 0], np.cross(c[:, 2], c[:, 3]))).sum()
        assert inside > 0, ('inside-out water', f)
    pack[f'v{f}'], pack[f'd{f}'], pack[f'f{f}'] = v.astype('f4'), vel.astype('f4'), fc.astype('i4')
np.savez(ROOT / 'maps' / 'water_frames.npz', **pack)
print('vertices', sum(len(pack[f'v{f}']) for f in range(N)), 'max speed mm/s', max(np.abs(pack[f'd{f}']).max() for f in range(N)))
a, b = pack['v239'], pack['v0']
print('drop bottom every 8 frames', [float(pack[f'v{f}'][:, 2].min().round(2)) for f in range(0, 126, 8)], [float(pack[f'v{f}'][:84*SEG, 2].min().round(2)) for f in range(130, 240, 8)])
print('loop heights', a[:, 2].min(), b[:, 2].min(), pack['v1'][:, 2].min())
