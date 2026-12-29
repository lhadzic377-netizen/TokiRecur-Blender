"""Coat colour, roughness, occlusion and fur relief, evaluated per point in model space."""
import numpy as np
from scipy.ndimage import map_coordinates, spline_filter

import horse_field as H
from horse_field import gauss, smoothstep

_rng = np.random.default_rng(7)
_N = 64
_LAT = spline_filter(_rng.random((_N, _N, _N)).astype(np.float64), order=2, mode="grid-wrap")


def noise(q):
    """Smooth value noise, roughly 0..1, period 64."""
    return map_coordinates(_LAT, np.mod(q, _N).T, order=2, mode="grid-wrap", prefilter=False)


def fbm(p, scale, octaves=4, gain=.5, seed=0.0):
    q = p / scale + seed
    out, amp, tot = 0, 1, 0
    for _ in range(octaves):
        out = out + amp * noise(q)
        tot += amp
        amp *= gain
        q = q * 2.03 + 11.7
    return out / tot


def srgb(*c):
    c = np.array(c) / 255.0
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[:, None]


def regions(p):
    x, u, v = H.to_head(p)
    f, z = p[:, 1], p[:, 2]
    head = smoothstep(-.06, .06, u + .25 * (v + .1)) * smoothstep(1.35, 1.50, z)
    head = head * smoothstep(-.36, -.24, v)
    leg = smoothstep(.98, .80, z)
    neck = smoothstep(.30, .62, .62 * (f - .4) + .78 * (z - 1.4) + .40) * (1 - head)
    return head, leg, neck


def fur_height(p, fine=1.0):
    """Lay of the coat: noise stretched along the hair direction, in metres."""
    x, u, v = H.to_head(p)
    f, z = p[:, 1], p[:, 2]
    head, leg, neck = regions(p)
    warp = (fbm(p, .05, 2, seed=3.1) - .5)
    w2 = (fbm(p, .03, 2, seed=8.3) - .5)

    def strands(along, c1, c2, L, W):
        a = noise(np.stack([along / L, c1 / W + warp * 9, c2 / W + w2 * 9], 1))
        b = noise(np.stack([along / (L * .55) + 21, c1 / (W * .52) + warp * 14, c2 / (W * .52) + 7], 1))
        return .6 * a + .4 * b - .5

    h = np.zeros(len(p))
    body = np.clip(1 - head - neck - leg, 0, 1)
    m = head > .01
    if m.any():
        s = np.zeros(len(p))
        q = strands(u + .35 * np.abs(x), x, v + .15 * u, .0085, .00085)
        h += head * q
    if (neck > .01).any():
        al = -.62 * f - .78 * z
        ac = .78 * f - .62 * z
        h += neck * strands(al + .35 * ac, x, ac - .35 * al, .012, .0011)
    if (body > .01).any():
        h += body * strands(f - .35 * z, x, z + .35 * f, .014, .0013)
    if (leg > .01).any():
        h += np.clip(leg - head, 0, 1) * strands(z, x, f, .012, .0011)
    return h


def blaze(p):
    """White face marking: a star that narrows to a stripe."""
    x, u, v = H.to_head(p)
    wob = (fbm(p, .020, 3, seed=5.5) - .5)
    c = .0025 + .006 * np.sin(u * 11 + .6) * smoothstep(.2, .5, u)
    w = np.interp(u, [.085, .105, .135, .165, .20, .25, .32, .40, .47, .505, .52],
                  [0, .013, .0235, .0245, .0175, .0100, .0080, .0072, .0058, .0024, 0])
    edge = np.abs(x - c) - w + wob * .0055
    fine = (noise(np.stack([u / .009, x / .0011, v / .003], 1)) - .5) * .0036
    return smoothstep(.0016, -.0016, edge + fine) * (w > 0) * smoothstep(-.05, -.03, v)


def skin_masks(p):
    x, u, v = H.to_head(p)
    X = np.abs(x)
    head, leg, neck = regions(p)
    n = fbm(p, .045, 3, seed=1.7) - .5
    muzzle = smoothstep(.385, .590, u + .05 * n * 2 - .10 * np.clip(v + .06, -.1, .1)) * head
    a, b, nn = H.eye_coords(X, p)
    r = np.sqrt(a * a + b * b + nn * nn)
    g = H.lid_gap(a, b)
    eye = smoothstep(.016, .004, g + .010 * n) * (r < .05) * (nn > -.01)
    rim = smoothstep(.0042, .0016, g) * (r < .042) * (nn > -.005)
    t, hh, s, o = H.ear_coords(X, p)
    w = H.ear_w(np.clip(t, -.2, 1.05))
    q = np.sqrt((s / w) ** 2 + (o / (.8 * w)) ** 2)
    isear = (t > .0) & (t < 1.1) & (q < 1.6)
    ear_in = isear * smoothstep(.93, .80, q) * smoothstep(.02, .12, t)
    ear_edge = isear * smoothstep(.10, .5, t) * smoothstep(.35, .8, np.abs(s / w)) * smoothstep(-.1, .3, o / w)
    ear_tip = isear * smoothstep(.62, .95, t)
    na, nb, nz = H.nostril_coords(X, p)
    nq = np.sqrt((na / .0225) ** 2 + (nb / .0128) ** 2)
    nostril = smoothstep(1.12, .85, nq) * smoothstep(.012, -.002, nz) * (np.abs(nz) < .05) * head
    return dict(muzzle=muzzle, eye=eye, rim=rim, ear_in=ear_in, ear_edge=ear_edge, ear_tip=ear_tip,
                nostril=nostril, head=head, leg=leg, neck=neck)


def occlusion(p, n):
    ao = np.zeros(len(p))
    for dist, w in ((.004, .30), (.011, .30), (.028, .28), (.06, .22)):
        d = H.field(p + n * dist)
        ao += w * np.clip((dist - d) / dist, 0, 1)
    return np.clip(1 - 1.15 * ao, .05, 1)


def micro(p):
    """Everything finer than the sculpt, as outward displacement in metres."""
    m = skin_masks(p)
    skin = np.clip(m["muzzle"] * .92 + m["rim"] + m["nostril"], 0, 1)
    h = fur_height(p) * .00034 * (1 - .82 * skin)
    pores = fbm(p, .0016, 2, seed=2.2) - .5
    wr = fbm(p * np.array([1, 1, 1.0]), .0045, 2, seed=9.1)
    h += skin * (pores * .00016 + (wr - .5) * .00030)
    hoof = smoothstep(.080, .074, p[:, 2])
    h = h * (1 - hoof) + hoof * (noise(np.stack([p[:, 0] / .0016, p[:, 1] / .0016, p[:, 2] / .03], 1)) - .5) * .0004
    return h


def coat(p, n):
    """Returns linear rgb, roughness, ao."""
    x, u, v = H.to_head(p)
    X = np.abs(x)
    f, z = p[:, 1], p[:, 2]
    m = skin_masks(p)
    ao = occlusion(p, n)
    big = fbm(p, .22, 3, seed=4.4) - .5
    mid = fbm(p, .035, 3, seed=6.1) - .5
    fur = fur_height(p)

    rich, warm, deep = srgb(106, 54, 34), srgb(134, 78, 49), srgb(56, 29, 21)
    black = srgb(27, 21, 19)
    c = np.tile(rich, (len(p), 1))
    c = mix(c, warm, np.clip(.42 + 1.2 * big + .3 * mid - .45 * n[:, 2], 0, 1) * .75)
    c = mix(c, deep, np.clip(smoothstep(.1, 1.0, n[:, 2]) * .55 + smoothstep(.0, .35, big) * .25, 0, 1))
    # face: darker down the nasal bone and around the jaw edge, redder on the cheek
    nose = gauss(X, .040) * smoothstep(.20, .42, u) * smoothstep(-.06, -.01, v) * m["head"]
    c = mix(c, deep, nose * .45)
    c = mix(c, warm, m["head"] * gauss(u - .20, .12) * gauss(v + .15, .07) * .35)
    c = mix(c, deep, m["head"] * smoothstep(.10, -.02, u) * smoothstep(.05, .02, X) * .7)

    c = mix(c, black, smoothstep(.66, .47, z + .12 * mid + .05 * big) * .97)           # black points
    crest = gauss(X, .024) * m["neck"] * smoothstep(.2, .8, n[:, 2] - .25 * n[:, 1])
    c = mix(c, black, np.clip(crest * 1.2, 0, 1) * .85)
    dock = smoothstep(-.80, -.86, f) * gauss(X, .06) * smoothstep(1.15, 1.35, z)
    c = mix(c, black, dock * .8)

    w = blaze(p)
    c = mix(c, srgb(226, 217, 208), w * .96)

    mz = srgb(44, 36, 35)
    c = mix(c, deep, smoothstep(0, .35, m["muzzle"]) * .75)
    c = mix(c, mz, smoothstep(.15, .95, m["muzzle"]) * .96)
    c = mix(c, srgb(92, 74, 68), smoothstep(.6, 1, m["muzzle"]) * smoothstep(.50, .72, fbm(p, .018, 3, seed=12.4)) * .40)
    lip = m["head"] * smoothstep(.55, .60, u) * gauss(v - H.mouth_v(u) - .006, .009)
    c = mix(c, srgb(84, 62, 58), lip * .35 * smoothstep(.4, .7, noise(p / .006)))
    c = mix(c, srgb(26, 15, 14), m["nostril"] * .95)
    c = mix(c, srgb(40, 25, 20), m["eye"] * .80)
    c = mix(c, srgb(20, 15, 14), m["rim"] * .95)
    c = mix(c, srgb(108, 80, 64), m["ear_in"] * .75)
    c = mix(c, black, np.clip(m["ear_edge"] * .75 + m["ear_tip"] * .6, 0, 1) * (1 - .6 * m["ear_in"]))

    hoof = smoothstep(.080, .074, z)
    hc = srgb(66, 58, 52) * (.75 + .5 * noise(np.stack([p[:, 0] / .004, f / .004, z / .05], 1)))[:, None]
    c = c * (1 - hoof[:, None]) + hc * hoof[:, None]

    skin = np.clip(m["muzzle"] + m["rim"] + m["nostril"], 0, 1)
    c = c * (1 + fur * 1.15 * (1 - .75 * skin) + .20 * mid + .10 * (fbm(p, .008, 2, seed=2.9) - .5) * 2)[:, None]
    c = c * (.42 + .58 * ao)[:, None]

    rough = .50 - .10 * fur + .10 * big
    rough = rough * (1 - skin) + skin * (.52 - .12 * m["rim"] + .2 * (noise(p / .003) - .5))
    rough = rough + .20 * w + .22 * m["ear_in"] + .35 * m["nostril"]
    rough = rough * (1 - hoof) + .42 * hoof
    return np.clip(c, .001, .95), np.clip(rough, .22, .95), ao
