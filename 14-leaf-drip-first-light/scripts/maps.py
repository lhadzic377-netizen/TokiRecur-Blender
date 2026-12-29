"""Leaf venation, PBR maps, dew layout and the forest light that surrounds the shot."""
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from leafgeo import S_MAX, Q_MAX, half_width, frame, surface

OUT = Path(__file__).resolve().parents[1] / 'maps'
cv2.setNumThreads(8)
rng = np.random.default_rng(5611)
PX = 60
H, W = int(S_MAX * PX), int(2 * Q_MAX * PX)
S, Q = np.meshgrid((np.arange(H) + .5) / PX, (np.arange(W) + .5) / PX - Q_MAX, indexing='ij')


def fbm(shape, cell, octaves=4, gain=0.5):
    h, w = shape
    total, amp, norm = np.zeros(shape, np.float32), 1.0, 0.0
    for _ in range(octaves):
        g = rng.standard_normal((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))).astype(np.float32)
        total += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        norm += amp * amp
        amp *= gain
        cell = max(cell / 2, 1.01)
    return total / np.sqrt(norm)


def save(name, img, bits=8):
    top = 255 if bits == 8 else 65535
    img = np.clip(img, 0, 1)
    if img.ndim == 3:
        img = img[:, :, ::-1]
    # Row 0 of the arrays is the leaf tip; image files start at the top (v = 1).
    cv2.imwrite(str(OUT / f'{name}.png'), (img[::-1] * top + 0.5).astype(np.uint8 if bits == 8 else np.uint16))


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x < .0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - .055)


# ------------------------------------------------------------------ veins
def pix(s, q):
    return np.stack([(np.asarray(q) + Q_MAX) * PX, np.asarray(s) * PX], -1)


def draw(img, s, q, width):
    p = np.round(pix(s, q) * 16).astype(np.int32)
    for k in range(len(p) - 1):
        cv2.line(img, tuple(map(int, p[k])), tuple(map(int, p[k + 1])), 255, max(1, int(round(width[k] * PX))), cv2.LINE_AA, 4)


second, third = np.zeros((H, W), np.uint8), np.zeros((H, W), np.uint8)
u = np.linspace(0, 1, 60)
branches = {-1: [], 1: []}
for side in (-1, 1):
    s0 = 4.4 + (1.5 if side > 0 else 0)
    while s0 < S_MAX + 16:
        edge = float(half_width(max(3, s0 - 5), side))
        reach = edge * rng.uniform(.88, .95)
        rise = reach * rng.uniform(.52, .64)
        wob = .10 * np.sin(u * rng.uniform(5, 8) + rng.uniform(0, 6))
        s = s0 - rise * (.55 * u + .45 * u ** 2.2) - 1.0 * u ** 7 + wob * u
        branches[side].append((s, side * reach * u))
        draw(second, s, side * reach * u, .20 * (1 - .72 * u) + .03)
        s0 += rng.uniform(3.0, 3.9)
for side in (-1, 1):
    for (sa, qa), (sb, qb) in zip(branches[side], branches[side][1:]):
        for t in np.arange(.07, .97, .085) + rng.uniform(-.02, .02, 11)[:len(np.arange(.07, .97, .085))]:
            i, j = int(t * 59), int(np.clip(t + rng.uniform(-.03, .13), 0, 1) * 59)
            m = np.linspace(0, 1, 24)
            bend = rng.uniform(-.28, .28) * np.sin(np.pi * m) + .05 * np.sin(m * 13 + rng.uniform(0, 6))
            draw(third, sa[i] * (1 - m) + sb[j] * m, qa[i] * (1 - m) + qb[j] * m + side * bend, np.full(24, .05))
        # Each secondary loops up to the next one near the margin.
        m = np.linspace(0, 1, 24)
        draw(third, sa[57] * (1 - m) + sb[50] * m, qa[57] * (1 - m) + qb[50] * m + side * .25 * np.sin(np.pi * m), np.full(24, .07))

wx, wy = fbm((H, W), 70, 3) * 3.6, fbm((H, W), 70, 3) * 3.6
gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
warp = lambda m: cv2.remap(m, np.float32(gx + wx), np.float32(gy + wy), cv2.INTER_LINEAR)
second, third = warp(second), warp(third)
near = lambda m: distance_transform_edt(m < 110).astype(np.float32) / PX
d2, d3 = near(second), near(third)
dm = np.abs(Q) / (0.30 + 0.011 * S)


def cells(size, drift):
    n = int(H * W / (size * PX) ** 2)
    pts = rng.random((n, 2)) * [W, H]
    p = np.stack([gx + fbm((H, W), 40, 2) * drift, gy + fbm((H, W), 40, 2) * drift], -1)
    dist, idx = cKDTree(pts).query(p, k=2, workers=16)
    return ((dist[..., 1] - dist[..., 0]) / 2 / PX).astype(np.float32), rng.standard_normal(n).astype(np.float32)[idx[..., 0]]


d4, tone4 = cells(.50, 3)
d5, tone5 = cells(.17, 1.5)
g = lambda d, w: np.exp(-(d / w) ** 2)
v2, v3, v4, v5 = g(d2, .10), g(d3, .055), g(d4, .030), g(d5, .020)
mid = np.exp(-(dm / .55) ** 4)
fine = fbm((H, W), 5, 2)
broad = fbm((H, W), 260, 4)
patch = fbm((H, W), 60, 4)

# ------------------------------------------------------------------ relief, mm
pillow = 1 - np.exp(-np.minimum(d2, np.minimum(d3 * 1.7, np.abs(Q) * .9)) / .38)
relief = .040 * pillow + .012 * (1 - np.exp(-d4 / .09)) + .030 * broad
relief -= .030 * v2 + .007 * v3
relief += .035 * mid - .035 * g(dm - 1.35, .6)
save('relief', (relief + .3) / .8, 16)
np.save(OUT / 'relief.npy', relief[::2, ::2].astype(np.float32))
micro = .5 * (1 - np.exp(-d5 / .035)) + .10 * fine + .25 * (1 - np.exp(-d4 / .06))
save('micro', micro * .7 + .1, 16)

# ------------------------------------------------------------------ colour
edge = np.where(Q > 0, half_width(S[:, :1], 1), half_width(S[:, :1], -1)) - np.abs(Q)
rim = np.exp(-np.clip(edge, 0, None) / .16)
lin = lambda *c: np.array(c, np.float32)
mixc = lambda a, b, t: a + (b - a) * np.clip(t, 0, 1)[..., None]
base = np.ones((H, W, 3), np.float32) * lin(.050, .150, .022)
base = mixc(base, lin(.082, .205, .030), .5 + .32 * broad + .20 * patch + .07 * tone4)
base = mixc(base, lin(.030, .092, .016), .16 + .15 * tone5 + .12 * fine - .2 * v4)
base = mixc(base, lin(.20, .33, .085), .20 * v4 + .33 * v3 + .55 * v2)
base = mixc(base, lin(.33, .42, .14), .85 * mid)
base = mixc(base, lin(.22, .075, .030), .55 * rim)
# Light through the blade: chlorophyll filters it yellow-green, thick ribs hold it back.
glow = np.ones((H, W, 3), np.float32) * lin(.235, .520, .022)
glow = mixc(glow, lin(.36, .66, .040), .5 + .30 * broad + .22 * patch + .10 * tone4 + .06 * tone5)
glow = mixc(glow, lin(.10, .27, .012), .12 + .10 * fine + .10 * tone5)
glow = mixc(glow, lin(.58, .76, .16), .28 * v4 + .40 * v3 + .62 * v2 + .10 * v5)
glow = mixc(glow, lin(.27, .36, .07), .80 * mid)
glow = mixc(glow, lin(.50, .20, .035), .50 * rim)
rough = .40 + .05 * patch + .035 * tone4 + .02 * fine + .08 * v2 + .08 * mid
# Weathering: pale mite stipple, a few brown flecks and one old scar.
for _ in range(420):
    s, q, r = rng.uniform(2, S_MAX), rng.uniform(-9, 9), rng.uniform(.018, .05)
    y, x, k = int(s * PX), int((q + Q_MAX) * PX), int(r * PX * 4) + 2
    sl = np.s_[max(0, y - k):y + k, max(0, x - k):x + k]
    m = np.exp(-(((S[sl] - s) ** 2 + (Q[sl] - q) ** 2) / r ** 2)) * rng.uniform(.25, .7)
    glow[sl], base[sl] = mixc(glow[sl], lin(.66, .74, .22), m), mixc(base[sl], lin(.26, .34, .12), m)
for s, q, r in [(8.2, -3.1, .10), (13.6, 4.9, .16), (16.9, -5.6, .13), (11.2, 1.9, .06), (19.3, 3.0, .09), (6.3, 1.7, .05)]:
    d = np.hypot(S - s, (Q - q) * 1.2) * (1 + .22 * fine)
    m, halo = np.exp(-(d / r) ** 4), np.exp(-(d / (r * 2.1)) ** 2) * .55
    glow, base = mixc(glow, lin(.62, .60, .08), halo), mixc(base, lin(.25, .26, .05), halo)
    glow, base = mixc(glow, lin(.12, .045, .012), m), mixc(base, lin(.075, .036, .016), m)
    rough += .25 * m

# ------------------------------------------------------------------ dew
kd_v = np.minimum(np.minimum(d2, d3 * 1.6), np.abs(Q) * .8)
beads, taken = [], []
sizes = np.concatenate([[1.02, .84, .76, .70, .64, .60, .56], np.sort(np.minimum(.046 * (1 - rng.random(4600)) ** -.47, .50))[::-1]])
grid = {}


def clear(s, q, r):
    for i in range(int(s) - 1, int(s) + 3):
        for j in range(int(q + 20) - 1, int(q + 20) + 3):
            for a, b, c in grid.get((i, j), ()):
                if (a - s) ** 2 + (b - q) ** 2 < (1.04 * (r + c) + .012) ** 2:
                    return False
    return True


for r in sizes:
    for _ in range(40 if r > .3 else 5):
        s = rng.uniform(2.6, 34)
        q = rng.uniform(-1, 1) * 10.4
        w = float(half_width(s, 1 if q > 0 else -1))
        if abs(q) > w - r * .8:
            continue
        # The sliding bead keeps the midrib swept; the wet tip has already drained.
        if abs(q) < 1.12 + r or (s < 5 and r > .16):
            continue
        near_vein = kd_v[min(H - 1, int(s * PX)), int((q + Q_MAX) * PX)]
        patchy = patch[min(H - 1, int(s * PX)), int((q + Q_MAX) * PX)]
        if r < .3 and rng.random() > .16 + .62 * np.exp(-near_vein / .16) + .22 * patchy:
            continue
        if not clear(s, q, r):
            continue
        grid.setdefault((int(s), int(q + 20)), []).append((s, q, r))
        beads.append((s, q, r))
        break
beads = np.array(beads)
margin = []
for side in (-1, 1):
    s = 3.0
    while s < 30:
        ss = np.linspace(s, s + 1.72, 60)
        tip = ss[np.argmax(half_width(ss, side))]
        if rng.random() < .62:
            r = rng.uniform(.07, .30) * min(1, tip / 9)
            margin.append((tip, side * (float(half_width(tip, side)) + r * .35), max(r, .05)))
        s += 1.72
np.savez(OUT / 'dew.npz', beads=beads, margin=np.array(margin))

# Light focused by each bead, traced for the bright break in the canopy on the camera side.
KEY = np.array([-.50, -.58, .64]); KEY /= np.linalg.norm(KEY)
n_ray = 700
gxr, gyr = np.meshgrid(np.linspace(-1.3, 1.3, n_ray), np.linspace(-1.3, 1.3, n_ray))


def focus(local, height):
    """Irradiance (1 = no bead) under a unit cap lit from direction `local` (across, along, out)."""
    R = (1 + height ** 2) / (2 * height)
    cz = height - R
    o = np.stack([gxr + local[0] * 4 / local[2], gyr + local[1] * 4 / local[2], np.full_like(gxr, 4.)], -1)
    d = -local
    oc = o - [0, 0, cz]
    b = oc @ d
    disc = b * b - ((oc ** 2).sum(-1) - R * R)
    t = -b - np.sqrt(np.maximum(disc, 0))
    p = o + d * t[..., None]
    hit = (disc > 0) & (p[..., 2] > 0)
    n = (p - [0, 0, cz]) / R
    cosi = -(n @ d)
    eta = 1 / 1.333
    k = 1 - eta ** 2 * (1 - cosi ** 2)
    rd = eta * d + (eta * cosi - np.sqrt(k))[..., None] * n
    land = p + rd * (-p[..., 2] / np.minimum(rd[..., 2], -1e-3))[..., None]
    trans = 1 - (.02 + .98 * (1 - np.clip(cosi, 0, 1)) ** 5)
    x, y = np.where(hit, land[..., 0], gxr), np.where(hit, land[..., 1], gyr)
    m = 96
    grid_, _, _ = np.histogram2d(y.ravel(), x.ravel(), bins=m, range=[[-1.3, 1.3]] * 2, weights=np.where(hit, trans, 1.).ravel())
    return cv2.GaussianBlur((grid_ / (n_ray / m) ** 2).astype(np.float32), (0, 0), 1.6)


wet, caustic = np.ones((H, W), np.float32), np.zeros((H, W), np.float32)
stamps = {}
for s, q, r in beads:
    c, t, b, nrm = frame(s)
    key = (round(s / 4), q > 0)
    if key not in stamps:
        e = .05
        ds = (surface(s + e, q) - surface(s - e, q)); dq = (surface(s, q + e) - surface(s, q - e))
        ds /= np.linalg.norm(ds); dq /= np.linalg.norm(dq)
        nn = np.cross(ds, dq); nn /= np.linalg.norm(nn)
        nn = nn if nn @ nrm > 0 else -nn
        loc = np.array([KEY @ dq, KEY @ ds, max(KEY @ nn, .25)]); loc /= np.linalg.norm(loc)
        stamps[key] = focus(loc, .86)
    k = int(np.ceil(1.3 * r * PX)) + 1
    y, x = s * PX, (q + Q_MAX) * PX
    y0, y1, x0, x1 = max(0, int(y) - k), min(H, int(y) + k + 1), max(0, int(x) - k), min(W, int(x) + k + 1)
    if y1 <= y0:
        continue
    lx = ((np.arange(x0, x1) + .5 - x) / PX / r / 1.3 + 1) / 2 * 96 - .5
    ly = ((np.arange(y0, y1) + .5 - y) / PX / r / 1.3 + 1) / 2 * 96 - .5
    mx, my = np.meshgrid(lx.astype(np.float32), ly.astype(np.float32))
    e = cv2.remap(stamps[key], mx, my, cv2.INTER_LINEAR, borderValue=1.)
    rr = np.hypot(S[y0:y1, x0:x1] - s, Q[y0:y1, x0:x1] - q) / r
    caustic[y0:y1, x0:x1] = np.maximum(caustic[y0:y1, x0:x1], np.clip(e - 1, 0, 7))
    # Soaked tissue is darker and the contact line darker still.
    shade = np.clip(e, .62, 1) * (1 - .10 * (rr < 1)) * (1 - .16 * np.exp(-((rr - 1.0) / .09) ** 2))
    wet[y0:y1, x0:x1] = np.minimum(wet[y0:y1, x0:x1], np.where(rr < 1.25, shade, 1))
base *= wet[..., None]
glow *= (.45 + .55 * wet)[..., None]
save('base', srgb(base))
save('glow', srgb(glow))
save('rough', rough)
save('caustic', caustic / 7, 16)
print('dew', len(beads), 'margin', len(margin), 'relief', relief.min().round(3), relief.max().round(3), 'caustic peak', caustic.max().round(2))

# ------------------------------------------------------------------ forest light, equirectangular
EH, EW = 2048, 4096
sky = np.zeros((EH, EW, 3), np.float32)
az = (np.arange(EW) + .5) / EW * 360 - 180       # 0 = straight ahead of the camera
el = 90 - (np.arange(EH) + .5) / EH * 180
A, E = np.meshgrid(az, el)


def lobe(a, e, wa, we, col, p=2):
    d = (np.abs((A - a + 180) % 360 - 180) / wa) ** p + (np.abs(E - e) / we) ** p
    return np.exp(-d)[..., None] * np.array(col, np.float32)


sky += np.array([.005, .017, .016], np.float32)
sky += np.clip((E + 25) / 90, 0, 1)[..., None] ** 1.5 * np.array([.05, .15, .10], np.float32)
sky += lobe(-38, 40, 40, 26, (2.0, 1.9, .95)) + lobe(-24, 55, 90, 26, (.75, 1.15, .95))
sky += lobe(150, 48, 46, 26, (1.5, 1.9, 2.2)) + lobe(-140, 38, 30, 22, (2.4, 2.9, 3.2))
sky += lobe(70, 28, 26, 20, (.35, .60, .22)) + lobe(0, 88, 400, 22, (.9, 1.25, 1.15))
sky += lobe(-9, 2, 7, 9, (.004, .040, .046)) + lobe(9, 7, 7, 8, (.050, .085, .012)) + lobe(2, -9, 14, 6, (.0, .012, .016))


def leaves(count, size, el_rng, lit, sigma=0.0, keep=None):
    """Foliage between the viewer and the sky, painted far to near."""
    layer, alpha = np.zeros_like(sky), np.zeros((EH, EW), np.float32)
    m = np.linspace(0, 1, 12)
    prof = np.sin(np.pi * m ** .8) * .27
    for _ in range(count):
        a, e = rng.uniform(-180, 180), rng.uniform(*el_rng)
        if keep and not keep(a, e):
            continue
        L, th = rng.uniform(*size) * EW / 360, rng.uniform(0, 2 * np.pi)
        px_, py_ = np.r_[m, m[::-1]] - .5, np.r_[prof, -prof[::-1]] * rng.uniform(.5, 1.2)
        stretch = 1 / max(.25, np.cos(np.radians(e)))
        x = (px_ * np.cos(th) - py_ * np.sin(th)) * L * stretch + (a + 180) / 360 * EW
        y = (px_ * np.sin(th) + py_ * np.cos(th)) * L + (90 - e) / 180 * EH
        back = sky[int(np.clip((90 - e) / 180 * EH, 0, EH - 1)), int((a + 180) / 360 * EW) % EW]
        # Backlit leaves glow with the sky behind them, others stay in shade.
        col = np.array([.010, .030, .010]) * rng.uniform(.3, 1.8) + back * np.array([.20, .34, .035]) * rng.uniform(.1, 1.1) * lit
        poly = [np.round(np.stack([x + o, y], 1) * 8).astype(np.int32) for o in (0, EW, -EW)]
        cv2.fillPoly(layer, poly, tuple(map(float, col)), cv2.LINE_AA, 3)
        cv2.fillPoly(alpha, poly, 1., cv2.LINE_AA, 3)
    if sigma:
        layer, alpha = cv2.GaussianBlur(layer, (0, 0), sigma), cv2.GaussianBlur(alpha, (0, 0), sigma)
        layer /= np.maximum(alpha, 1e-3)[..., None]
    a = np.clip(alpha, 0, 1)[..., None]
    sky[:] = sky * (1 - a) + layer * a


open_view = lambda a, e: not (abs(a) < 13 and abs(e) < 9 and rng.random() < .8)
leaves(5200, (2, 6), (-20, 75), 1.0, keep=open_view)
leaves(1500, (5, 13), (-10, 80), .9, keep=lambda a, e: open_view(a, e) and not (abs(a + 38) < 24 and abs(e - 42) < 16))
leaves(900, (6, 16), (-85, -8), .4)
for a, w in [(-62, 2.4), (-19, 1.1), (31, 1.7), (58, 3.0), (104, 2.2), (-110, 3.2), (170, 2.6)]:
    trunk = np.exp(-(np.abs((A - a - 2.5 * np.sin(E / 21) + 180) % 360 - 180) / w) ** 6) * (np.clip((62 - E) / 25, 0, 1)) * (E > -30)
    sky[:] = sky * (1 - .9 * trunk[..., None]) + trunk[..., None] * .9 * np.array([.012, .013, .009])
# Pinholes of low sun through the canopy become the soft discs behind the leaf.
holes = np.zeros((EH, EW, 3), np.float32)
# Before that, sink the strip straight behind the leaf into blue-green shade.
view_mask = np.exp(-(np.abs(A) / 15) ** 4 - (np.abs(E) / 10) ** 4)[..., None]
shade = np.array([.0035, .017, .019], np.float32) + lobe(-4.5, 2, 2.8, 2.6, (.022, .085, .052)) + lobe(3.4, -1.2, 2.4, 2.2, (.030, .070, .010)) + lobe(-1.2, -2.8, 2.6, 1.3, (.002, .014, .024))
sky = sky * (1 - .93 * view_mask) + shade * .93 * view_mask
spots = [(-4.4, 2.1, .075, 11), (-3.5, 1.3, .055, 9), (-4.9, .4, .05, 6), (-2.7, 2.0, .045, 6), (2.6, -2.2, .045, 5),
         (-3.1, .1, .04, 3.2), (-4.1, -1.0, .04, 2.2), (-2.0, 1.0, .035, 2.4)]
for a, e, r, power in spots:
    d = np.hypot(A - a, E - e)
    holes += (1 / (1 + np.exp(np.minimum((d - r * 1.6) / .03, 60))))[..., None] * np.array([.86, .80, .14], np.float32) * power * .55
for _ in range(260):
    a, e = rng.normal(-38, 17), rng.normal(40, 11)
    d = np.hypot((A - a) * np.cos(np.radians(e)), E - e)
    holes += np.exp(-(d / rng.uniform(.12, .45)) ** 2)[..., None] * np.array([1., .86, .52], np.float32) * rng.uniform(2, 14)
sky += holes
sky += np.exp(-(np.hypot((A + 36) * .77, E - 39) / 1.5) ** 4)[..., None] * np.array([1., .88, .60], np.float32) * 90
# Breaks in the canopy behind the camera: these are what glints on the dew.
for _ in range(9):
    a, e, r = rng.normal(-139, 8), rng.normal(41, 6), rng.uniform(.4, 1.15)
    d = np.hypot((A - a) * np.cos(np.radians(e)), E - e) * (1 + .25 * np.sin(5 * np.arctan2(E - e, A - a) + a))
    sky += np.exp(-(d / r) ** 6)[..., None] * np.array([.88, .97, 1.], np.float32) * rng.uniform(110, 240)
sky = cv2.GaussianBlur(sky.astype(np.float32), (0, 0), 1.2)
# Blender's equirect has +y at u = 0.25 with azimuth increasing to the left.
sky = np.roll(sky, -EW // 4, 1)
cv2.imwrite(str(OUT / 'forest.hdr'), sky[:, :, ::-1].astype(np.float32))
view = np.roll(sky, EW // 4, 1)
cv2.imwrite(str(OUT.parent / 'preview' / 'forest_view.jpg'), (srgb(view / (1 + view))[:, :, ::-1] * 255).astype(np.uint8)[::2, ::2])
sheet = np.concatenate([srgb(base)[:1500], srgb(glow)[:1500], np.repeat(np.clip(caustic / 4, 0, 1)[:1500, :, None], 3, 2)], 1)
cv2.imwrite(str(OUT.parent / 'preview' / 'leaf_maps.jpg'), (sheet[:, :, ::-1] * 255).astype(np.uint8))
