"""Pendant drop pinch-off, solved as an axisymmetric column of water.

The column is cut into slices that each keep a fixed volume, so the water volume is
conserved exactly by construction. Node motion follows from the gradient of
surface energy + gravity, with viscous stretching and radial inertia included.

Units: mm, ms, mg. z points down, z = 0 is the contact ring on the leaf tip.
"""
from pathlib import Path
import json
import sys

import numpy as np
from numba import njit

ROOT = Path(__file__).resolve().parents[1]
RHO, GAMMA, GRAV = 1.0, 0.072, 9.81e-3
# Four times water's viscosity: keeps the thinnest filament resolvable, still far
# too small to change the drop-scale motion (Ohnesorge number stays near 0.01).
MU = 4.0e-3
RING = 1.12
H_CUT = 0.022
NMAX = 1400


@njit(cache=True)
def forces(z, vol, n, pinned, F, h, L):
    """n slices, n + 1 nodes. Fills F with -dE/dz."""
    pi = np.pi
    dEdL = np.zeros(n)
    for i in range(n):
        L[i] = z[i + 1] - z[i]
        h[i] = np.sqrt(vol[i] / (pi * L[i]))
    for i in range(n - 1):
        a, b = h[i], h[i + 1]
        d = 0.5 * (L[i] + L[i + 1])
        s = np.sqrt((a - b) ** 2 + d * d)
        sa = pi * s + pi * (a + b) * (a - b) / s
        sb = pi * s - pi * (a + b) * (a - b) / s
        sd = pi * (a + b) * d / s
        dEdL[i] += GAMMA * (sa * (-a / (2 * L[i])) + 0.5 * sd)
        dEdL[i + 1] += GAMMA * (sb * (-b / (2 * L[i + 1])) + 0.5 * sd)
    # End caps; a pinned top is a frustum from the contact ring to the first slice.
    for end in (0, n - 1):
        a, d = h[end], 0.5 * L[end]
        r = RING if (end == 0 and pinned) else 0.0
        s = np.sqrt((a - r) ** 2 + d * d)
        sa = pi * s + pi * (a + r) * (a - r) / s
        sd = pi * (a + r) * d / s
        dEdL[end] += GAMMA * (sa * (-a / (2 * L[end])) + 0.5 * sd)
    for k in range(n + 1):
        f = 0.0
        if k > 0:
            f -= dEdL[k - 1]
            f += 0.5 * RHO * vol[k - 1] * GRAV
        if k < n:
            f += dEdL[k]
            f += 0.5 * RHO * vol[k] * GRAV
        F[k] = f


@njit(cache=True)
def step(z, v, vol, n, pinned, dt, drag, F, h, L):
    forces(z, vol, n, pinned, F, h, L)
    a = np.zeros(n + 1)
    b = np.zeros(n + 1)
    c = np.zeros(n + 1)
    d = np.zeros(n + 1)
    for i in range(n):
        m = 0.5 * RHO * vol[i]
        rad = RHO * vol[i] * h[i] ** 2 / (8 * L[i] ** 2)
        # Von Neumann shock term: only acts where slices are being crushed together.
        squeeze = max(0.0, v[i] - v[i + 1])
        visc = np.pi * h[i] ** 2 / L[i] * (3 * MU + 2.0 * RHO * L[i] * squeeze)
        # Radial inertia rises as a slice flattens (c ~ 1/L^3), which resists the squash.
        # Implicit while closing, explicit while stretching.
        visc += 1.5 * rad * squeeze / L[i]
        stiff = rad + dt * visc
        b[i] += m + stiff
        b[i + 1] += m + stiff
        c[i] -= stiff
        a[i + 1] -= stiff
        dv = v[i + 1] - v[i]
        d[i] += dt * visc * dv
        d[i + 1] -= dt * visc * dv
        if dv > 0:
            push = dt * 1.5 * rad * dv * dv / L[i]
            d[i] -= push
            d[i + 1] += push
        d[i] -= dt * drag * m * v[i]
        d[i + 1] -= dt * drag * m * v[i + 1]
    for k in range(n + 1):
        d[k] += dt * F[k]
    if pinned:
        b[0], c[0], d[0] = 1.0, 0.0, 0.0
        a[1] = 0.0
    for k in range(1, n + 1):
        w = a[k] / b[k - 1]
        b[k] -= w * c[k - 1]
        d[k] -= w * d[k - 1]
    x = d[n] / b[n]
    v[n] += x
    for k in range(n - 1, -1, -1):
        x = (d[k] - c[k] * x) / b[k]
        v[k] += x
    for k in range(n + 1):
        z[k] += dt * v[k]


@njit(cache=True)
def remesh(z, v, vol, n, pinned):
    def target(hh):
        return min(0.06, max(0.014, 0.22 * hh))
    # Threads too thin to see next to a free end snap back into the body they hang from.
    for side in (0, 1):
        if side == 0 and pinned:
            continue
        cut = -1
        for j in range(n - 1):
            i = j if side == 0 else n - 1 - j
            edge = z[i] - z[0] if side == 0 else z[n] - z[i + 1]
            if edge > 0.14 and cut < 0:
                break
            if edge > 0.3:
                break
            if np.sqrt(vol[i] / (np.pi * (z[i + 1] - z[i]))) < 0.9 * H_CUT:
                cut = j
        if cut < 0 or cut >= n - 2:
            continue
        gone = cut + 1
        if side == 0:
            vol[gone] += vol[:gone].sum()
            for k in range(gone, n):
                vol[k - gone] = vol[k]
            for k in range(gone, n + 1):
                z[k - gone], v[k - gone] = z[k], v[k]
        else:
            vol[n - gone - 1] += vol[n - gone:n].sum()
        n -= gone
    i = 0
    while i < n:
        L = z[i + 1] - z[i]
        h = np.sqrt(vol[i] / (np.pi * L))
        if L > 1.7 * target(h) and n < NMAX - 2:
            # Share the volume by the local slope so splitting does not make steps.
            lo = vol[i - 1] / (z[i] - z[i - 1]) if i > 0 else vol[i] / L
            hi = vol[i + 1] / (z[i + 2] - z[i + 1]) if i < n - 1 else vol[i] / L
            t = 0.125 * (hi - lo) / (vol[i] / L)
            t = max(-0.2, min(0.2, t)) * 0.5
            for k in range(n, i, -1):
                z[k + 1], v[k + 1] = z[k], v[k]
            for k in range(n - 1, i, -1):
                vol[k + 1] = vol[k]
            total = vol[i]
            vol[i], vol[i + 1] = total * (0.5 - t), total * (0.5 + t)
            z[i + 1] = 0.5 * (z[i] + z[i + 2])
            v[i + 1] = 0.5 * (v[i] + v[i + 2])
            n += 1
            i += 1
        i += 1
    i = 0
    while i < n - 1 and n > 2:
        L0, L1 = z[i + 1] - z[i], z[i + 2] - z[i + 1]
        h = np.sqrt((vol[i] + vol[i + 1]) / (np.pi * (L0 + L1)))
        if L0 + L1 < 0.9 * target(h) or min(L0, L1) < 0.3 * target(h):
            vol[i] += vol[i + 1]
            for k in range(i + 1, n - 1):
                vol[k] = vol[k + 1]
            for k in range(i + 1, n):
                z[k], v[k] = z[k + 1], v[k + 1]
            n -= 1
        i += 1
    return n


@njit(cache=True)
def advance(z, v, vol, n, pinned, span, drag, inflow):
    """Integrates one body for `span` ms, or until its neck is thin enough to cut."""
    F, h, L = np.zeros(NMAX + 1), np.zeros(NMAX), np.zeros(NMAX)
    t, since = 0.0, 0
    n = remesh(z, v, vol, n, pinned)
    while t < span:
        dt = span - t
        for i in range(n):
            l = z[i + 1] - z[i]
            r = np.sqrt(vol[i] / (np.pi * l))
            stiff = np.sqrt(RHO * l * l * max(l, 0.35 * r) / GAMMA)
            dt = min(dt, 0.11 * stiff)
            closing = v[i] - v[i + 1]
            if closing > 0:
                dt = min(dt, 0.12 * l / closing)
        dt = max(dt, 1e-7)
        z0, v1 = z[:n + 1].copy(), v[:n + 1].copy()
        for attempt in range(40):
            step(z, v, vol, n, pinned, dt, drag, F, h, L)
            safe = True
            for i in range(n):
                if not (z[i + 1] - z[i] > 0.6 * (z0[i + 1] - z0[i])):
                    safe = False
                    break
            if safe:
                break
            z[:n + 1], v[:n + 1] = z0, v1
            dt *= 0.5
        if inflow > 0:
            vol[0] += inflow * dt
        t += dt
        since += 1
        tight = False
        for i in range(n):
            if z[i + 1] - z[i] < 0.0045:
                tight = True
        if since >= 12 or tight:
            n = remesh(z, v, vol, n, pinned)
            since = 0
            for i in range(3, n - 3):
                if np.sqrt(vol[i] / (np.pi * (z[i + 1] - z[i]))) < H_CUT:
                    away = min(z[i] - z[0], z[n] - z[i])
                    if away > 0.14:
                        return n, t, i
    return n, t, -1


class Body:
    def __init__(self, z, v, vol, pinned, tag):
        self.n = len(vol)
        self.z, self.v, self.vol = np.zeros(NMAX + 1), np.zeros(NMAX + 1), np.zeros(NMAX)
        self.z[:self.n + 1], self.v[:self.n + 1], self.vol[:self.n] = z, v, vol
        self.pinned, self.tag = pinned, tag

    def volume(self):
        return self.vol[:self.n].sum()

    def snapshot(self):
        n = self.n
        return dict(tag=self.tag, pinned=self.pinned, z=self.z[:n + 1].copy(),
                    v=self.v[:n + 1].copy(), vol=self.vol[:n].copy())


def start(volume):
    n = 60
    depth = 1.0
    for _ in range(60):
        depth -= (np.pi * depth * (3 * RING ** 2 + depth ** 2) / 6 - volume) / (np.pi * (RING ** 2 + depth ** 2) / 2)
    z = np.linspace(0, depth, n + 1)
    big = (RING ** 2 + depth ** 2) / (2 * depth)
    centre = depth - big
    mid = 0.5 * (z[1:] + z[:-1])
    vol = np.pi * (big ** 2 - (mid - centre) ** 2) * np.diff(z)
    vol *= volume / vol.sum()
    return Body(z, np.zeros(n + 1), vol, True, 'tip')


def simulate(v0, critical, fill=190.0, merge=3.0, after=125.0, dt_out=0.25):
    """Fill slowly to just under critical, merge a bead, then let it go undamped."""
    tip = start(v0)
    bodies = [tip]
    advance_all = []
    # settle
    for _ in range(80):
        tip.n, _, _ = advance(tip.z, tip.v, tip.vol, tip.n, True, 0.5, 0.6, 0.0)
    log, pinches, t = [], [], 0.0
    slow = critical - merge - v0
    while True:
        phase = 'fill' if t < fill else 'merge' if t < fill + 14 else 'free'
        if phase == 'fill':
            inflow, drag = slow / fill * 1.0, 0.25
        elif phase == 'merge':
            inflow, drag = merge / 14, 0.10
        else:
            inflow, drag = 0.0, 0.0
        fresh = []
        for body in bodies:
            left = dt_out
            flow = inflow if body.tag == 'tip' else 0.0
            d = drag
            if pinches:
                # Wetted leaf and drag of the contact film calm the leftover water.
                d = 0.045 if body.tag == 'tip' else 0.004
            while left > 1e-9:
                body.n, used, cut = advance(body.z, body.v, body.vol, body.n, body.pinned, left, d, flow)
                left -= used
                if cut >= 0:
                    n, k = body.n, cut + 1
                    low = Body(body.z[k:n + 1], body.v[k:n + 1], body.vol[k:n], False,
                               'drop' if not pinches else f'bead{len(pinches)}')
                    if pinches and body.tag == 'drop':
                        # A cut off the crown of the falling drop: the crown is the satellite.
                        low.tag, body.tag = 'drop', f'bead{len(pinches)}'
                    body.n = k
                    pinches.append((t + dt_out - left, float(body.z[k])))
                    print('pinch', pinches[-1], 'below', round(low.volume(), 4), 'above', round(body.volume(), 4), flush=True)
                    if low.volume() > 2e-4:
                        low.n, _, _ = advance(low.z, low.v, low.vol, low.n, False, left, d, 0.0)
                        fresh.append(low)
        bodies = [b for b in bodies + fresh if b.volume() > 2e-4]
        t += dt_out
        log.append((t, [b.snapshot() for b in bodies]))
        if pinches and t > pinches[0][0] + after:
            break
        if t > 700:
            print('no pinch', round(sum(b.volume() for b in bodies), 2))
            break
    return log, pinches


if __name__ == '__main__':
    critical = float(sys.argv[1]) if len(sys.argv) > 1 else 34.0
    v0 = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
    log, pinches = simulate(v0, critical)
    before = [s for t, s in log if t <= pinches[0][0]][-1]
    vb = sum(b['vol'].sum() for b in before)
    va = [sum(b['vol'].sum() for b in s) for t, s in log if t > pinches[0][0]]
    tip = [b for b in log[-1][1] if b['tag'] == 'tip'][0]
    print(f'volume before {vb:.5f} mm3, after min {min(va):.5f} max {max(va):.5f}; left on tip {tip["vol"].sum():.3f}')
    print('bodies at end', [(b['tag'], round(b['vol'].sum(), 4)) for b in log[-1][1]])
    np.save(ROOT / 'maps' / 'water_log.npy', np.array([log, pinches], dtype=object), allow_pickle=True)
    json.dump(dict(pinches=pinches, before=vb, after=[min(va), max(va)], left=float(tip['vol'].sum())),
              open(ROOT / 'maps' / 'water.json', 'w'), indent=1)
