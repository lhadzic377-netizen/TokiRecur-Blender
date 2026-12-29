"""One clock for picture, lens effects and sound. Seconds, metres, degrees. y is forward, z is up."""
import numpy as np

FPS, FRAMES = 24, 576
CUT = 23.30                                   # picture goes black
HIT = 23.10                                   # jaws reach the lens
LENS, SENSOR, W, H = 20., 36., 1920, 1080
SPLIT = (6.02, 6.98)                          # waterline is on the goggles somewhere in here
BREATHS = [8.75, 11.7, 14.7]                  # exhales that release bubbles underwater
STARTLE = 17.25
SCATTER = 17.0
PASS = (18.45, 20.9)                           # the shape at the edge of sight
ATTACK = 20.98
SCHOOL = (12.2, 21.5)                         # fish exist; far out of sight at both ends
# The wave that takes you: direction it travels, speed, when its crest passes overhead, size.
ROGUE = dict(yaw=8., speed=9.2, at=8.15, high=4.3, long=6.6, wide=27., lean=2.6)


def time(frame):
    return (np.asarray(frame, float) - 1) / FPS


def curve(*keys):
    """Smooth curve through the keys that never overshoots them (PCHIP)."""
    x, y = np.array(keys, float).T
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    if len(x) > 2:
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        same = d[:-1] * d[1:] > 0
        m[1:-1][same] = ((w1 + w2)[same] / (w1[same] / d[:-1][same] + w2[same] / d[1:][same]))

    def f(t):
        t = np.clip(t, x[0], x[-1])
        i = np.clip(np.searchsorted(x, t, 'right') - 1, 0, len(h) - 1)
        u = (t - x[i]) / h[i]
        return (1 + 2 * u) * (1 - u) ** 2 * y[i] + u * (1 - u) ** 2 * h[i] * m[i] + u * u * (3 - 2 * u) * y[i + 1] + u * u * (u - 1) * h[i] * m[i + 1]
    return f


def wobble(t, seed, rate=.5, octaves=3):
    """Smooth handheld drift in roughly -1..1."""
    rng = np.random.default_rng(seed)
    out = 0.
    for o in range(octaves):
        for _ in range(2):
            out = out + np.sin(2 * np.pi * rate * 1.9 ** o * rng.uniform(.7, 1.3) * np.asarray(t) + rng.uniform(0, 7)) * .5 ** o * .36
    return out


# Lens height over the local water. Positive is air.
above = curve((0, .34), (5.3, .30), (5.75, .19), (6.05, .034), (6.20, -.008), (6.36, -.014), (6.50, .012), (6.62, .010),
              (6.80, -.030), (6.95, -.060), (7.3, -.24), (8.0, -.62), (9.2, -1.15), (11, -1.85), (13, -2.65), (16, -3.9), (18.5, -4.8), (21.5, -5.35), (24, -5.5))
_yaw = curve((0, -6), (2.2, 4), (4.2, 1), (5.5, -2), (6.6, 5), (7.6, 12), (9.2, 8), (11.5, -4), (13.4, -14), (15.0, 6), (16.2, 15), (17.1, 13),
             (17.8, 2), (18.6, -4), (19.4, 2), (19.85, 24), (20.4, 31), (20.9, 23), (21.5, 3), (22.1, -5), (22.6, -2), (23.1, 0), (24, 0))
_pitch = curve((0, 3), (1.8, -1), (3.4, 5), (4.8, 6), (5.7, 12), (6.3, 6), (7.0, -4), (7.8, 4), (8.8, 24), (9.9, 35), (11.6, 38), (12.8, 20),
               (13.8, -8), (14.8, -20), (16.0, -7), (17.1, -5), (18.2, -14), (19.4, -9), (20.2, -10), (21.2, -15), (22.2, -15), (22.75, -10), (23.05, -2), (23.2, 6), (24, 10))
_roll = curve((0, -3), (1.6, 5), (3.2, -4), (4.7, 3), (5.8, -6), (6.6, 7), (7.4, -9), (8.6, 4), (10.5, -3), (12.5, 5), (15, -2), (17.2, 3), (19.5, -4),
              (20.4, -6), (21.6, 1), (22.6, 2), (23.05, -5), (23.25, 9), (24, 9))
_calm = curve((0, 1), (6, 1.1), (7, 1.6), (8.5, .8), (12, .55), (17, .5), (17.3, 1.3), (18.2, .45), (20.6, .40), (22.2, .30), (22.7, 1.2), (24, 1.6))


def rogue(t):
    """Distance of the crest ahead of the swimmer, and how grown it is."""
    return ROGUE['speed'] * (ROGUE['at'] - t), curve((1.6, 0), (4.6, 1), (8.2, 1), (10.5, .55), (13, 0))(t)


def shake(t):
    """Water shoved ahead of the shark, then the hit itself."""
    push = np.exp(-((t - 23.0) / .16) ** 2) * .35
    hit = np.where(t > HIT - .02, np.exp(-(t - HIT + .02) / .16), 0)
    return push + hit


def look(t):
    c, s = _calm(t), shake(t)
    breath = np.sin(2 * np.pi * t / 3.0) * (t < 18) * .5
    yaw = _yaw(t) + 1.7 * c * wobble(t, 1, .42) + 4 * s * np.sin(t * 79)
    pitch = _pitch(t) + 1.5 * c * wobble(t, 2, .47) + breath + 5 * s * np.sin(t * 91 + 1)
    roll = _roll(t) + 1.8 * c * wobble(t, 3, .36) + 5 * s * np.sin(t * 67 + 2)
    return yaw, pitch, roll


def sway(t):
    """Sideways drift of the swimmer."""
    c = _calm(t)
    back = curve((0, 0), (22.55, 0), (23.0, -.10), (23.3, -.42), (24, -.6))(t)
    return .10 * c * wobble(t, 4, .22), .05 * t * (t < 7) + .35 * (t >= 7) + .10 * c * wobble(t, 5, .2) + back


def basis(yaw, pitch, roll):
    """Columns: right, up, back, as Blender cameras use."""
    y, p, r = np.radians([-yaw, pitch, roll])
    f = np.array([-np.sin(y) * np.cos(p), np.cos(y) * np.cos(p), np.sin(p)])
    right = np.array([np.cos(y), np.sin(y), 0])
    up = np.cross(right, f)
    right, up = right * np.cos(r) + up * np.sin(r), up * np.cos(r) - right * np.sin(r)
    return np.stack([right, up, -f], 1)


def flash(t):
    """Lightning: (strength, yaw of the strike)."""
    s, yaw = 0., 0.
    for at, power, where in ((1.55, .55, -28), (1.68, 1., -28), (1.92, .5, -28), (4.62, .9, 14), (4.74, 1.5, 14), (5.02, .7, 14), (10.35, .5, 0), (10.48, .8, 0), (19.02, .22, 0), (19.20, .32, 0)):
        d = t - at
        v = power * np.where(d >= 0, np.exp(-d / .075), np.exp(-(d / .018) ** 2))
        s = s + v
        yaw = where if abs(float(np.mean(d))) < .6 else yaw
    return s, yaw


def aim(yaw, pitch):
    y, p = np.radians(yaw), np.radians(pitch)
    return np.array([np.sin(y) * np.cos(p), np.cos(y) * np.cos(p), np.sin(p)])


ATTACK_D = curve((20.9, 15.5), (21.3, 12.9), (21.7, 10.3), (22.2, 7.0), (22.6, 4.35), (22.85, 2.45), (23.0, 1.22), (23.1, .60), (23.2, .34), (23.3, .24), (24, .24))
MOUTH = np.array([.30, 0., -.20])


# How much of the animal the water lets through, on top of ordinary distance haze.
# Zero is exactly the colour of the water behind it, so nothing can switch on or off in view.
def ramp(*keys):
    f = curve(*keys)
    return lambda t: float(f(t))


SHARK_SEEN = ramp((18.3, 1), (19.35, 1), (20.0, .55), (20.75, 0), (21.0, 0), (21.5, .18), (22.0, .62), (22.45, 1), (24, 1))
FISH_SEEN = ramp((12.3, 0), (13.2, .12), (14.2, .6), (15.2, 1), (17.7, 1), (18.6, .5), (19.6, .12), (20.6, 0), (24, 0))


def shark(t, cam):
    """Rig pose at time t given camera position, or None when it's out of the film."""
    if t >= ATTACK - .05:
        d = float(ATTACK_D(t))
        near = np.clip((t - 22.2) / .9, 0, 1); near = near * near * (3 - 2 * near)
        l = aim(-9 + 9 * near + 1.6 * np.sin(t * 5), -23 + 17 * near)
        heading = -l
        extra = np.radians(3 + 11 * near)
        side = np.cross(heading, [0, 0, 1.]); side /= np.linalg.norm(side)
        up = np.cross(side, heading)
        fwd = heading * np.cos(extra) + up * np.sin(extra)
        # Seen three-quarter on at first, so the length of the body reads; then it turns in.
        off = np.radians(float(curve((20.9, 58), (21.7, 44), (22.25, 20), (22.6, 4), (22.8, 0), (24, 0))(t)))
        fwd = fwd * np.cos(off) + side * np.sin(off)
        roll = -14 + 17 * near
        jaw = float(curve((22.3, 1), (22.52, 5), (22.80, 26), (22.98, 43), (23.08, 46), (23.2, 45), (23.3, 36))(t))
        opened = np.clip((jaw - 6) / 40, 0, 1)
        phase = float(curve((20.9, -.35), (22.0, .95), (22.6, 2.2), (23.3, 4.05))(t))
        return dict(at=cam + l * d, anchor=MOUTH, fwd=fwd, roll=roll, phase=phase, amp=float(curve((21.3, .75), (22.4, 1.1), (23.0, .9))(t)),
                    jaw=jaw, lift=13 * opened, bite=float(opened), pec=-4 + 4 * float(near), feather=-8 - 16 * float(near))
    if PASS[0] - .05 <= t <= PASS[1] + .03:
        # Slides in from the right edge, angling away, and the dark closes over it.
        fwd = np.array([-.56, .82, -.08]); fwd /= np.linalg.norm(fwd)
        at = np.array([6.9, 3.6, -5.9]) + fwd * 4.3 * (t - PASS[0])
        return dict(at=at, anchor=np.array([2., 0, 0]), fwd=fwd, roll=8., phase=t * 1.15, amp=.95, jaw=2., lift=0., bite=0., pec=0., feather=4.)
    return None
