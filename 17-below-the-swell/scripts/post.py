"""Everything between the scene and the eye: rain, specks, light shafts, waterline, wet lens, goggles, grade.

Usage: post.py in_dir out_dir [height] [frame,frame,...]
"""
import os
import sys
from multiprocessing import get_context
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'pylib')]
import cv2
import numba as nb
import numpy as np
import OpenEXR

import timeline as T

CACHE = HERE.parent / 'cache'
C = dict(np.load(CACHE / 'camera.npz'))
POS = np.c_[C['xy'], C['z']]
FOC = T.LENS / T.SENSOR                        # focal length in frame widths
ASPECT = T.H / T.W
APERTURE = T.LENS / 1000 / 5.6 / 2
SHUTTER = .22 / T.FPS
GAP = .045
FOCUS = T.curve((0, 9), (5.6, 5), (6.6, .8), (8.2, 1.5), (9.8, 3), (13, 3), (21.5, 5), (22.4, 4.5), (22.9, 1.6), (23.05, .7), (23.2, .35))
EXPOSE = T.curve((0, 2.0), (5.7, 2.05), (6.3, 3.0), (6.9, 5.5), (7.4, 7.5), (8.6, 6.5), (9.6, 4.2), (11.4, 4.4), (12.9, 7), (14.5, 14), (18, 18), (21.3, 23), (22.4, 26), (23.0, 29), (23.12, 30), (23.29, 9), (24, 9))
LAST = int(round(T.CUT * T.FPS))               # last frame with a picture


_spray = np.load(CACHE / 'spray.npy')


def cam_at(t):
    f = np.clip(t * T.FPS, 0, T.FRAMES - 1)
    i = min(int(f), T.FRAMES - 2)
    return POS[i] + (POS[i + 1] - POS[i]) * (f - i), T.basis(*T.look(np.float64(t)))


def smooth(x, a, b):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def blur(im, s):
    return cv2.GaussianBlur(im, (0, 0), s) if s > .3 else im


def grid(w, h):
    """Lens coordinates: x -1..1 across, y up, both in half-widths."""
    return np.meshgrid((np.arange(w, dtype=np.float32) + .5) / w * 2 - 1, ASPECT * (1 - (np.arange(h, dtype=np.float32) + .5) / h * 2))


def load(path, w, h):
    parts = {p.name(): p for p in OpenEXR.File(str(path)).parts}
    im = parts['ViewLayer.Combined'].channels['ViewLayer.Combined'].pixels[..., :3].astype(np.float32)
    z = parts['ViewLayer.Depth'].channels['ViewLayer.Depth.Z'].pixels.astype(np.float32)
    im = np.clip(np.nan_to_num(im), 0, 60)
    if im.shape[1] != w:
        im = cv2.resize(im, (w, h), interpolation=cv2.INTER_CUBIC).clip(0); z = cv2.resize(z, (w, h), interpolation=cv2.INTER_NEAREST)
    return im, np.minimum(z, 1e4)


# ---------------------------------------------------------------- particles in the scene

@nb.njit(cache=True, fastmath=True)
def splat(img, depth, a, b, z, rad, col, soft):
    """Adds soft capsules from a to b (pixels), hidden behind nearer things. Energy is kept as they blur."""
    H, W = depth.shape
    for k in range(len(z)):
        x0, y0, x1, y1, r = a[k, 0], a[k, 1], b[k, 0], b[k, 1], rad[k]
        lo_x, hi_x = int(max(min(x0, x1) - r - 1, 0)), int(min(max(x0, x1) + r + 2, W))
        lo_y, hi_y = int(max(min(y0, y1) - r - 1, 0)), int(min(max(y0, y1) + r + 2, H))
        if lo_x >= hi_x or lo_y >= hi_y:
            continue
        cx, cy = int((x0 + x1) / 2), int((y0 + y1) / 2)
        if 0 <= cx < W and 0 <= cy < H and depth[cy, cx] < z[k]:
            continue
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy + 1e-6
        for j in range(lo_y, hi_y):
            for i in range(lo_x, hi_x):
                px, py = i + .5 - x0, j + .5 - y0
                u = (px * dx + py * dy) / L2
                u = 0. if u < 0 else (1. if u > 1 else u)
                d = np.sqrt((px - u * dx) ** 2 + (py - u * dy) ** 2) / r
                if d < 1:
                    g = (1 - d * d) if soft else (1. if d < .8 else (1 - d) * 5)
                    for c in range(3):
                        img[j, i, c] += col[k, c] * g


def project(p, t, w):
    """World points to pixels at time t, plus distance along the view."""
    c, R = cam_at(t)
    q = (p - c) @ R
    z = np.maximum(-q[:, 2], 1e-4)
    f = FOC * w
    return np.stack([w / 2 + q[:, 0] / z * f, w * ASPECT / 2 - q[:, 1] / z * f], 1).astype(np.float32), z.astype(np.float32), -q[:, 2] > .05


def box(seed, n, size, t, drift):
    """Points filling a box that follows the camera while each point stays put in the world."""
    p = np.random.default_rng(seed).uniform(0, 1, (n, 3)) * size + np.asarray(drift) * t
    c, _ = cam_at(t)
    return (p - c + np.array(size) / 2) % np.array(size) + c - np.array(size) / 2


def disc(z, t, w):
    return 2 * APERTURE * np.abs(1 / z - 1 / float(FOCUS(t))) * FOC * w / 2


def rain(im, depth, t, w, light):
    size, vel = (16., 16., 14.), np.array([1.9, -2.6, -9.2])
    p = box(3, 19000, size, t, vel)
    keep = np.linalg.norm(p - cam_at(t)[0], axis=1) < 7.9
    p = p[keep]
    a, z, ok = project(p - vel * SHUTTER / 2, t - SHUTTER / 2, w)
    b, z1, ok1 = project(p + vel * SHUTTER / 2, t + SHUTTER / 2, w)
    ok &= ok1 & (z > .7)
    a, b, z = a[ok], b[ok], z[ok]
    r = np.maximum(.0010 / z * FOC * w + disc(z, t, w), .75 * w / 1920)
    true = .0010 / z * FOC * w * .02 / .09
    amt = np.clip(true / r, 0, .5) * 6.5 * smooth(z, 9, 5)
    splat(im, depth, a, b, z, r.astype(np.float32), (amt[:, None] * light[None]).astype(np.float32), True)


def spray(im, depth, t, w, light):
    """Spindrift torn off the big crest by the wind."""
    a = _spray
    age = t - (a[:, 0] - 1) / T.FPS
    rng = np.random.default_rng(6)
    v = rng.normal(0, 1, (len(a), 3)) * [1.3, 1.3, .9] + [1.2, -5.5, 2.2]
    life = rng.uniform(.25, .95, len(a))
    k = (age >= 0) & (age < life)
    if not k.any():
        return
    a, v, age, life = a[k], v[k], age[k][:, None], life[k]
    pos = lambda s: a[:, 1:] + v * (age + s) + np.array([0, 0, -4.9]) * (age + s) ** 2 + [0, 0, .06]
    p0, z, ok = project(pos(-SHUTTER / 2), t - SHUTTER / 2, w)
    p1, _, ok1 = project(pos(SHUTTER / 2), t + SHUTTER / 2, w)
    mm = (.004 + np.random.default_rng(7).gamma(1.2, .010, len(_spray))[k])
    ok &= ok1 & (z > .4)
    r = np.maximum(mm / z * FOC * w + disc(z, t, w), .8 * w / 1920)
    amt = np.minimum((mm / z * FOC * w / r) ** 1.3, 1) * .55 * (1 - age[:, 0] / life) ** .7
    splat(im, depth, p0[ok], p1[ok], z[ok], r[ok].astype(np.float32), (amt[:, None] * light[None] * .8)[ok].astype(np.float32), True)


def snow(im, depth, t, w):
    """Drifting specks. They part around the shark."""
    size = (8., 8., 8.)
    p = box(9, 11000, size, t, (.035, -.02, -.022))
    p[:, 2] += (C['z'] - T.above(C['t']))[min(int(t * 24), 575)]
    p[:, 2] = (p[:, 2] - POS[min(int(t * 24), 575), 2] + 4) % 8 - 4 + POS[min(int(t * 24), 575), 2]
    p = p + .03 * np.sin(p[:, [1, 2, 0]] * 2.1 + t * np.array([.6, .5, .7]))
    s = T.shark(t, cam_at(t)[0])
    if s is not None:
        head = s['at'] - s['fwd'] * (0 - s['anchor'][0]) * 1.
        q = p - head
        along = -(q @ s['fwd'])
        side = q + along[:, None] * s['fwd']
        r = np.linalg.norm(side, axis=1) + 1e-6
        girth = .52 * smooth(along, -.6, 1.3) * smooth(along, 7, 3)
        p = p + side / r[:, None] * (np.sqrt(r ** 2 + girth ** 2) - r)[:, None] - s['fwd'] * (-.25 * np.exp(-(along / .8) ** 2 - (r / .8) ** 2))[:, None]
    vz = np.gradient(C['z'] - T.above(C['t']))[min(int(t * 24), 575)] * T.FPS * SHUTTER / 2 * np.array([0, 0, 1.])
    a, z, ok = project(p - vz, t - SHUTTER / 2, w)
    b, _, ok1 = project(p + vz, t + SHUTTER / 2, w)
    keep = ok & ok1 & (z > .32) & (z < 4.) & (np.abs(a[:, 0] - w / 2) < w * .6) & (np.abs(a[:, 1] - w * ASPECT / 2) < w * .4) & (p[:, 2] < C['surf'][min(int(t * 24), 575), 0] - .1)
    rng = np.random.default_rng(10)
    mm = np.minimum(.00022 + rng.gamma(1.4, .00022, len(p)), .0010)[keep]
    shine = rng.uniform(.5, 1.4, len(p))[keep]
    a, b, z = a[keep], b[keep], z[keep]
    _, R = cam_at(t)
    px = mm / z * FOC * w
    r = np.maximum(np.sqrt(px ** 2 + disc(z, t, w) ** 2), .8 * w / 1920)
    L = np.linalg.norm(b - a, axis=1)
    # Light falls from above, so specks fade with depth like everything else.
    dep = max(-C['h'][min(int(t * 24), 575)], 0)
    amb = .085 * np.exp(-.15 * dep) * (1 + 1.5 * float(T.flash(t)[0]))
    amt = np.minimum(px ** 2 * np.pi / (np.pi * r ** 2 + 2 * r * L), 1) * shine * amb * np.exp(-.27 * z) * 1.5
    splat(im, depth, a, b, z, r.astype(np.float32), (amt[:, None] * np.array([.72, .95, 1.])).astype(np.float32), True)


def tile(seed, n=512, power=1.6):
    rng = np.random.default_rng(seed)
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    f = np.fft.fft2(rng.normal(0, 1, (n, n))) * np.where((k > 1.5) & (k < 40), np.maximum(k, 1) ** -power, 0)
    x = np.fft.ifft2(f).real
    return ((x - x.min()) / np.ptp(x)).astype(np.float32)


_tiles = {}


def shafts(depth, t, w, h):
    """Marches each view ray through moving beams that hang from the surface."""
    if not _tiles:
        _tiles[0], _tiles[1] = tile(1), tile(2)
    sw, sh = 480, 270
    x, y = grid(sw, sh)
    c, R = cam_at(t)
    d = np.stack([x / (2 * FOC), y / (2 * FOC), -np.ones_like(x)], -1) @ R.T
    n = np.linalg.norm(d, axis=-1, keepdims=True); d /= n
    dz = cv2.resize(depth, (sw, sh), interpolation=cv2.INTER_AREA) * n[..., 0]
    top = C['surf'][min(int(t * 24), 575), 0]
    out = np.zeros((sh, sw), np.float32)
    ds = .42
    jit = (np.random.default_rng(int(t * 24)).random((sh, sw)) - .5) * ds
    for i in range(30):
        s = (i + .5) * ds + jit
        p = c + d * s[..., None]
        dep = np.clip(top - p[..., 2], 0, 40)
        u = p[..., 0] + dep * .20; v = p[..., 1] - dep * .28
        a = cv2.remap(_tiles[0], ((u * .30 + t * .035) % 1 * 511).astype(np.float32), ((v * .30 + t * .02) % 1 * 511).astype(np.float32), cv2.INTER_LINEAR)
        b = cv2.remap(_tiles[1], ((u * .21 - t * .028) % 1 * 511).astype(np.float32), ((v * .21 + t * .03) % 1 * 511).astype(np.float32), cv2.INTER_LINEAR)
        beam = smooth(a * b, .12, .62)
        out += beam * np.exp(-.27 * s - .24 * dep) * (s < dz) * (top > p[..., 2]) * smooth(s, .3, 1.6) * ds
    return cv2.resize(blur(out.astype(np.float32), 5), (w, h), interpolation=cv2.INTER_CUBIC).clip(0)


# ---------------------------------------------------------------- water on the lens

_story = {}


def lens_story():
    """Simulates rain on the glass once: impacts, runs, trails, and the wet film left by each dip."""
    if _story:
        return _story
    path = CACHE / 'lens.npz'
    if path.exists():
        _story.update(np.load(path, allow_pickle=True)); return _story
    rng = np.random.default_rng(44)
    drops, frames, films = [], [], []
    fw, fh = 240, 135
    gx, gy = grid(fw, fh)
    film = np.zeros((fh, fw), np.float32)
    end = 330
    for f in range(-70, end):
        t = f / T.FPS
        tt = max(t, 0)
        i = int(np.clip(f, 0, 575))
        under = waterline(tt, gx, gy)[0] if tt > 5.8 else np.zeros_like(film)
        dry = C['h'][i] > 0
        if dry:
            for _ in range(rng.poisson(1.15)):
                drops.append(dict(x=rng.uniform(-1, 1), y=rng.uniform(-.56, .56), r=.0035 + rng.gamma(2., .0034), v=0., age=0., wob=rng.uniform(0, 7), go=rng.uniform(.018, .030)))
        roll = np.radians(float(T.look(np.float64(tt))[2]))
        g = np.array([-np.sin(roll), -np.cos(roll)])
        new = []
        for d in drops:
            d['age'] += 1 / T.FPS
            if d['r'] > d['go']:
                stick = .5 + .5 * np.sin(d['wob'] + t * 5.3) * np.sin(d['wob'] * 2 + t * 2.1)
                d['v'] += ((.25 + 26 * (d['r'] - d['go'])) * stick - d['v']) * .22
                step = d['v'] / T.FPS
                d['x'] += g[0] * step + .0012 * np.sin(d['wob'] + d['y'] * 40)
                d['y'] += g[1] * step
                if step > .003 and rng.random() < .75:
                    new.append(dict(x=d['x'] + rng.normal(0, d['r'] * .2), y=d['y'] - g[1] * d['r'] * 1.4, r=d['r'] * rng.uniform(.14, .34), v=0., age=0., wob=0., go=1.))
                    d['r'] *= .994
            else:
                d['v'] *= .7
        drops += new
        drops.sort(key=lambda d: -d['r'])
        for a in range(len(drops)):                              # merging
            if drops[a]['r'] <= .008:
                break
            for b in range(a + 1, len(drops)):
                if drops[b]['r'] and (drops[a]['x'] - drops[b]['x']) ** 2 + (drops[a]['y'] - drops[b]['y']) ** 2 < (drops[a]['r'] + .6 * drops[b]['r']) ** 2:
                    drops[a]['r'] = min((drops[a]['r'] ** 3 + drops[b]['r'] ** 3) ** (1 / 3), .036); drops[b]['r'] = 0
        kept = []
        for d in drops:
            ix, iy = int(np.clip((d['x'] + 1) / 2 * fw, 0, fw - 1)), int(np.clip((1 - d['y'] / ASPECT) / 2 * fh, 0, fh - 1))
            shrink = .9965 if d['go'] < 1 else .985
            d['r'] *= shrink
            if d['r'] > .0022 and d['y'] > -.66 and under[iy, ix] < .5:
                kept.append(d)
        drops = kept[:260]
        film = np.maximum(np.roll(film, 1, 0) * .45 + film * .47, under)     # drains downward
        film = np.maximum(film - .012, 0) if dry else np.maximum(film, under)
        if f >= 0:
            frames.append(np.array([[d['x'], d['y'], d['r'], d['v'], d['wob']] for d in drops], np.float32).reshape(-1, 5))
            films.append((film * 255).astype(np.uint8))
    obj = np.empty(len(frames), object)
    for i, a in enumerate(frames):
        obj[i] = a
    np.savez(path, drops=obj, film=np.array(films))
    _story.update(drops=obj, film=np.array(films))
    return _story


def waterline(t, x, y):
    """How far each point of the glass is into the water (0 air, 1 water), and signed distance in metres."""
    f = np.clip(t * T.FPS, 0, T.FRAMES - 1); i = int(round(f))
    _, R = cam_at(t)
    e = .033
    P = np.stack([x / (2 * FOC), y / (2 * FOC), -np.ones_like(x)], -1) * e @ R.T
    s = C['surf'][i]
    ripple = .0013 * np.sin(x * 3.7 + t * 15) + .0006 * np.sin(x * 8.3 - t * 24 + 1) + .00022 * np.sin(x * 19 + t * 37)
    d = C['h'][i] + P[..., 2] - np.clip(s[1], -.2, .2) * P[..., 0] - np.clip(s[2], -.2, .2) * P[..., 1] + ripple
    return smooth(-d, -.0004, .0004).astype(np.float32), d.astype(np.float32)


@nb.njit(cache=True, fastmath=True)
def raise_drops(H_, gx, gy, body, drops, w, h, aspect):
    """Writes each drop's inverted-lens offsets, body mask and height."""
    for k in range(len(drops)):
        x, y, r, v, wob = drops[k]
        cx, cy, rr = (x + 1) / 2 * w, (1 - y / aspect) / 2 * h, r * w / 2
        tall = 1 + min(v * 1.1, .8)
        for j in range(int(max(cy - rr * tall * 1.5, 0)), int(min(cy + rr * 1.5 + 1, h))):
            for i in range(int(max(cx - rr * 1.3, 0)), int(min(cx + rr * 1.3 + 1, w))):
                dx, dy = (i + .5 - cx) / rr, (j + .5 - cy) / rr
                if dy < 0:
                    dy /= tall
                    dx *= 1 + .45 * min(v * 1.5, 1.) * (-dy)
                a = np.arctan2(dy, dx)
                q = np.sqrt(dx * dx + dy * dy) * (1 + .07 * np.sin(2 * a + wob) + .05 * np.sin(3 * a + wob * 2.3))
                if q < 1:
                    z = np.sqrt(1 - q * q)
                    if z > H_[j, i]:
                        H_[j, i] = z
                        gx[j, i], gy[j, i] = dx, dy
                        body[j, i] = min((1 - q) * rr * .55, 1.)


def wet_lens(im, t, w, h, story, air):
    f = int(round(t * T.FPS))
    if f >= len(story['drops']):
        return im
    k = w / 1920
    drops = story['drops'][f]
    H_, gx, gy, body = (np.zeros((h, w), np.float32) for _ in range(4))
    if len(drops):
        raise_drops(H_, gx, gy, body, drops, w, h, ASPECT)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    film = cv2.resize(story['film'][f].astype(np.float32) / 255, (w, h), interpolation=cv2.INTER_CUBIC) * (1 - np.clip(blur(air[1], 16 * k) * 2.2, 0, 1))
    out = im
    if film.max() > .02:
        # Sheets of water sliding off the glass smear and bend the view.
        if not _tiles:
            _tiles[0], _tiles[1] = tile(1), tile(2)
        u, v = X / w, Y / w
        a = cv2.remap(_tiles[0], (u * 1.3 % 1 * 511), ((v * .30 - t * .75) % 1 * 511), cv2.INTER_LINEAR)
        b = cv2.remap(_tiles[1], (u * 2.9 % 1 * 511), ((v * .45 - t * 1.1) % 1 * 511), cv2.INTER_LINEAR)
        n = blur(a * .6 + b * .4, 9 * k)
        gy_, gx_ = np.gradient(n)
        s_ = 1 / (np.hypot(gx_, gy_).std() + 1e-9)
        amt = smooth(film, 0., .8)
        bent = cv2.remap(blur(im, 4 * k), X + np.clip(gx_ * s_, -3, 3) * amt * 16 * k, Y + np.clip(gy_ * s_, -3, 3) * amt * 30 * k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        bent *= (1 + .10 * np.clip(gy_ * s_, -2, 2) * amt)[..., None]
        m = smooth(film, .02, .5)[..., None]
        out = out * (1 - m) + bent * m
    if len(drops):
        # A drop is a tiny fisheye: it shows the whole scene upside down.
        small = blur(cv2.resize(im, (w // 4, h // 4), interpolation=cv2.INTER_AREA), 1.4)
        z = np.clip(1 - gx ** 2 - gy ** 2, 0, 1)
        bend = (1.05 - .45 * z)
        mx = (w / 2 + (X - w / 2) * .55 - gx * bend * w * .40) / 4; my = (h / 2 + (Y - h / 2) * .55 - gy * bend * h * .46) / 4
        seen = cv2.remap(small, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        q2 = np.clip(gx ** 2 + gy ** 2, 0, 1)
        seen *= (1.12 - .80 * q2 ** 3)[..., None]
        glint = np.exp(-((gx + .28) ** 2 + (gy + .46) ** 2) / .020) * body
        seen += glint[..., None] * im.mean((0, 1)) * 2.2
        soft = 2.0 * k
        m = blur(body, soft)[..., None]
        seen = blur(seen * body[..., None], soft) / np.maximum(blur(body, soft)[..., None], 1e-3)
        shade = blur(np.roll(body, int(3 * k) + 1, 0), 5 * k)[..., None]
        out = out * (1 - .22 * shade * (1 - m)) * (1 - m) + seen * m
    return out


def join(a, b, t, w, h):
    """Air above, water below, and the thick bright-dark lip of water between them."""
    x, y = grid(w, h)
    m, d = waterline(t, x, y)
    k = w / 1920
    lip = np.exp(-(d / .0016) ** 2)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    gy, gx = np.gradient(blur(d, 3 * k))
    n = np.hypot(gx, gy) + 1e-9
    push = lip * 60 * k
    a = cv2.remap(a, X - gx / n * push, Y - gy / n * push, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    b = cv2.remap(b, X + gx / n * push * .7, Y + gy / n * push * .7, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    m = blur(m, 2.2 * k)[..., None]
    out = a * (1 - m) + b * m
    out *= (1 - .80 * np.exp(-((d + .0002) / .00055) ** 2))[..., None]
    out += (np.exp(-((d - .0011) / .0005) ** 2) * .30)[..., None] * a.mean((0, 1)) * 1.4
    return out, m[..., 0]


# ---------------------------------------------------------------- goggles

def opening(x, y):
    """Signed distance to the edge of the view: negative inside."""
    n = 3.4
    q = ((np.abs(x) / .998) ** n + (np.abs(y + .004) / .562) ** n) ** (1 / n)
    d = (q - 1) * .562
    nose = .185 - np.hypot(x * .86, y + .665)
    nose = nose
    k = .10
    hh = np.maximum(k - np.abs(d - nose), 0) / k
    return np.maximum(d, nose) + hh * hh * k * .25


def goggles(im, t, w, h):
    x, y = grid(w, h)
    d = opening(x, y)
    k = w / 1920
    # Light bends as the lens curves into its frame.
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    edge = np.exp(np.clip(d, -1, 0) / .045)
    cx, cy = (X - w / 2), (Y - h / 2)
    for_c = []
    for c, s in enumerate((1.0008, 1., .9993)):
        g = s * (1 - .045 * edge)
        for_c.append(cv2.remap(im[..., c], w / 2 + cx * (1 + (g - 1) * (cx ** 2 + cy ** 2) / (w * .5) ** 2), h / 2 + cy * (1 + (g - 1) * (cx ** 2 + cy ** 2) / (w * .5) ** 2), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT))
    im = np.stack(for_c, -1).clip(0)
    small = cv2.resize(im, (96, 54), interpolation=cv2.INTER_AREA)
    wide = cv2.resize(blur(small, 7), (w, h), interpolation=cv2.INTER_CUBIC)
    # Breath mist creeps in from the edge.
    breath = .5 + .5 * np.sin(2 * np.pi * t / 3.0)
    if not _tiles:
        _tiles[0], _tiles[1] = tile(1), tile(2)
    n = cv2.remap(_tiles[0], (X / w * 511 * .8) % 511, (Y / w * 511 * .8) % 511, cv2.INTER_LINEAR)
    mist = np.exp(np.clip(d, -1, 0) / .075) * (.30 + .16 * breath * (t < 18.5)) * smooth(n, .15, .75)
    haze = blur(im, 13 * k) * .80 + wide * .26
    im = im * (1 - mist[..., None]) + haze * mist[..., None]
    # Soft black silicone that only picks up light from the water in front of it.
    gyy, gxx = np.gradient(d)
    ln = np.hypot(gxx, gyy) + 1e-9
    face = np.clip(.55 + .45 * (gyy / ln), 0, 1)                 # lower rim faces the light from above
    lipv = np.exp(-((d - .012) / .009) ** 2) * .16 + np.exp(-((d - .045) / .020) ** 2) * .05 + .012
    rim = wide * (lipv * (.35 + .9 * face))[..., None]
    a = smooth(d, -.010, .009)[..., None]
    shadow = 1 - .55 * np.exp(np.clip(d, -1, 0) / .050)[..., None]
    return im * shadow * (1 - a) + rim * a


# ---------------------------------------------------------------- finish

def grade(im, t, f, w, h):
    k = w / 1920
    im = im * float(EXPOSE(t))
    hot = np.maximum(im - .75, 0)
    glow = sum(blur(hot, s * k) * g for s, g in ((6, .10), (22, .07), (70, .05)))
    im = im + glow + blur(im, 40 * k) * .025
    im = im * np.array([.985, 1.0, 1.03], np.float32)
    im = im * .60
    im = (im * (2.51 * im + .03)) / (im * (2.43 * im + .59) + .14)
    im = np.clip(im, 0, 1) ** 1.13
    lum = im @ np.array([.2126, .7152, .0722], np.float32)
    im = lum[..., None] + (im - lum[..., None]) * .82
    # Cold shadows, neutral highlights.
    sh = np.exp(-lum / .16)[..., None]
    im = im * (1 + sh * np.array([-.12, .0, .06]))
    im = np.clip(im, 0, 1) ** (1 / 2.2)
    rng = np.random.default_rng(f + 999)
    g = blur(rng.normal(0, 1, (h, w, 1)).astype(np.float32), .62 * max(k, .5))
    g = g.reshape(h, w, 1) * 1.8
    im = im + g * (.0060 + .0085 * (1 - np.abs(2 * np.sqrt(lum)[..., None] - .8)).clip(0))
    return np.clip(im * 255 + rng.uniform(-.5, .5, im.shape), 0, 255).round().astype(np.uint8)


def frame(args):
    src, dst, f, w, h = args
    cv2.setNumThreads(1)
    t = (f - 1) / T.FPS
    out = Path(dst) / f'p{f:04d}.png'
    if f > LAST:
        cv2.imwrite(str(out), np.zeros((h, w, 3), np.uint8)); return f
    hgt = C['h'][f - 1]
    wet = np.zeros((h, w), np.float32)

    def air(path):
        im, z = load(path, w, h)
        lit = np.percentile(im.reshape(-1, 3)[::97], 82, axis=0)
        spray(im, z, t, w, lit)
        rain(im, z, t, w, lit * .9)
        return im

    def sea(path):
        im, z = load(path, w, h)
        dep = max(-hgt, 0)
        im += shafts(z, t, w, h)[..., None] * np.array([.030, .062, .070], np.float32) * (1 + 1.6 * float(T.flash(t)[0])) * float(T.curve((6, .05), (8, .16), (13, .13), (18, .07), (21.5, .04), (24, .035))(t))
        snow(im, z, t, w)
        return im
    src = Path(src)
    if abs(hgt) < GAP:
        im, wet = join(air(src / f'f{f:04d}a.exr'), sea(src / f'f{f:04d}b.exr'), t, w, h)
    elif hgt > 0:
        im = air(src / f'f{f:04d}.exr')
    else:
        im = sea(src / f'f{f:04d}.exr'); wet[:] = 1
    im = wet_lens(im.astype(np.float32), t, w, h, lens_story(), (None, wet))
    im = goggles(im.astype(np.float32), t, w, h)
    cv2.imwrite(str(out), grade(im.astype(np.float32), t, f, w, h)[..., ::-1])
    return f


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    h = int(sys.argv[3]) if len(sys.argv) > 3 else T.H
    w = h * 16 // 9
    Path(dst).mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 4:
        frames = [int(x) for x in sys.argv[4].split(',')]
    else:
        frames = sorted({int(p.name[1:5]) for p in Path(src).glob('f*.exr') if '.part' not in p.name})
        if len(frames) > 500:
            frames = list(range(1, T.FRAMES + 1))
    lens_story()
    # Fresh processes: forked ones can inherit a locked thread pool and hang.
    with get_context('spawn').Pool(min(12, len(frames))) as pool:
        for i, f in enumerate(pool.imap_unordered(frame, [(src, dst, f, w, h) for f in frames])):
            pass
    print('post done', len(frames))
