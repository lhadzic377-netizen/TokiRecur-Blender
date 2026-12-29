"""Shape and motion of the leaf, shared by the texture, water and Blender scripts.

Millimetres. The water's contact ring is the origin, x right, y away from the camera,
z up. s runs along the midrib from the tip, q across the blade.
"""
import numpy as np

N = 240
PINCH = 126.0          # zero-based frame at which the neck snaps
RATE = 1.05            # ms of real time per frame around the snap
S_MAX, Q_MAX = 44.0, 13.0
RING = 1.12
TIP_DIP = 0.42         # how far the leaf tip pokes into the hanging water

_s = np.linspace(0, 70, 7001)
_lean = np.radians(9 + 47 * (1 - np.exp(-(_s / 17) ** 1.35)))
_back = np.radians(13 + 15 * np.sin(np.clip(_s / 34, 0, 1.4) * 1.5))
_T = np.stack([np.sin(_lean) * np.cos(_back), np.sin(_back), np.cos(_lean) * np.cos(_back)], 1)
_C = np.concatenate([[[0, 0, 0]], np.cumsum(0.5 * (_T[1:] + _T[:-1]) * (_s[1] - _s[0]), 0)])
_C[:, 2] -= TIP_DIP
_C[:, 1] -= 0.02


def _pick(table, s):
    s = np.asarray(s, float)
    return np.stack([np.interp(s, _s, table[:, i]) for i in range(3)], -1)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def frame(s):
    """Centre, along-midrib, across and outward (camera-side) directions."""
    c, t = _pick(_C, s), unit(_pick(_T, s))
    face = np.array([-0.30, -1.0, 0.18]) + np.asarray(s, float)[..., None] * np.array([0.004, 0, 0.004])
    b = unit(np.cross(face, t))
    n = unit(np.cross(t, b))
    return c, t, b, n


def teeth(s, side):
    s = np.asarray(s, float)
    phase = s / 1.72 + 0.16 * np.sin(s * 0.83 + side) + (0.43 if side > 0 else 0.0)
    f = phase % 1.0
    size = 0.75 + 0.35 * np.sin(2.4 * np.floor(phase) + side)
    # Teeth point at the tip: a slow rise away from it would look back to front.
    saw = np.where(f < 0.24, f / 0.24, ((1 - f) / 0.76) ** 0.85)
    return size * (saw - 0.45)


def half_width(s, side):
    s = np.asarray(s, float)
    base = 10.6 * (1 - np.exp(-(s / 10.5) ** 1.22)) * (1 - 0.35 * np.clip((s - 26) / 30, 0, 1) ** 2)
    base = base * (1 + 0.03 * np.sin(s * 0.31 + 1.7 * side)) + 0.035
    return base + 0.40 * teeth(s, side) * np.clip((s - 1.4) / 5, 0, 1) ** 0.8


def surface(s, q, relief=None):
    """Point on the blade; relief is a height in mm along the outward normal."""
    s, q = np.broadcast_arrays(np.asarray(s, float), np.asarray(q, float))
    c, t, b, n = frame(s)
    a = np.abs(q)
    fold = -0.20 * a ** 1.12 + 0.0040 * a ** 2.2
    wave = (0.34 * np.sin(s * 0.42 + 0.8 * np.sign(q)) + 0.17 * np.sin(s * 0.93 + 2)) * (a / 8) ** 1.7
    curl = -0.0105 * np.where(q > 0, a, 0) ** 2.0
    h = fold + wave + curl
    if relief is not None:
        h = h + relief
    return c + b * q[..., None] + n * h[..., None]


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# Level with the tip, so the tip dips straight down and stays on the drop's axis.
ANCHOR = np.array([46.0, 9.0, -0.4])


def sag(f):
    """Tip displacement in mm (down is negative) on the 240-frame loop."""
    f = np.asarray(f, float) % N
    k = f - PINCH
    load = smooth(f / 58) * 0.62 + smooth((f - 52) / 40) * 0.38
    held = -0.95 * load
    k0 = np.maximum(k, 0)
    free = -0.95 * np.exp(-k0 / 21) * np.cos(2 * np.pi * k0 / 44) * (1 - smooth((k - 80) / 33))
    breeze = 0.05 * np.sin(2 * np.pi * f / N) + 0.022 * np.sin(6 * np.pi * f / N + 1)
    return np.where(k <= 0, held, free) + breeze


def swing(f):
    """Rotation of the leaf about its stalk, radians about +y."""
    return sag(f) / ANCHOR[0]


def sway(points, f):
    """Applies the leaf's motion at frame f to points fixed to the leaf."""
    a = float(swing(f))
    p = np.asarray(points, float) - ANCHOR
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * p[..., 0] + s * p[..., 2], p[..., 1], -s * p[..., 0] + c * p[..., 2]], -1) + ANCHOR


def bead_s(f):
    """Midrib position of the sliding bead; None when no bead is on the leaf."""
    f = float(f) % N
    k = f - N if f > 150 else f
    if k < -44 or k > 75:
        return None
    u = (k + 44) / (58 + 44)
    # Contact-line pinning: it creeps, lets go, creeps again.
    path = u + 0.055 * np.sin(2 * np.pi * 3 * u) / 1.0 * (1 - u)
    if k <= 58:
        return 24.0 - 19.9 * path
    return 4.1 - 2.9 * smooth((k - 58) / 26) * 1.6
