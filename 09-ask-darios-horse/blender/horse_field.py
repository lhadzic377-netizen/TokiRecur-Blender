"""Implicit anatomical horse. Model space is (x lateral, f forward, z up) in metres.

Every part is a signed field; smooth unions blend them, and displacements add
the fine anatomy. Blender space is (x, -f, z).
"""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import map_coordinates, spline_filter

FAR = 10.0


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def gauss(x, s):
    return np.exp(-(x / s) ** 2)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- head frame
HEAD_ANGLE = np.radians(48)
POLL = np.array([0.0, 0.935, 2.03])
HU = np.array([0.0, np.cos(HEAD_ANGLE), -np.sin(HEAD_ANGLE)])
HV = np.array([0.0, np.sin(HEAD_ANGLE), np.cos(HEAD_ANGLE)])


def to_head(p):
    q = p - POLL
    return q[:, 0], q @ HU, q @ HV


def head_point(x, u, v):
    return POLL + np.array([x, 0, 0]) + u * HU + v * HV


def head_dir(x, u, v):
    return unit(np.array([x, 0, 0]) + u * HU + v * HV)


# ------------------------------------------------------------------- lofting
class Loft:
    """Star-shaped sections (x, v) swept along a planar axis in (f, z)."""

    ANG = 49

    def __init__(self, s, sections, center, axis=None, cap0=0.0, cap1=0.0, M=256):
        s = np.asarray(s, float)
        self.s0, self.s1 = s[0], s[-1]
        self.M = M
        th = np.linspace(0, np.pi, self.ANG)
        R = np.zeros((len(s), self.ANG))
        for i, sec in enumerate(sections):
            sec = np.asarray(sec, float)
            x, v = sec[:, 0], sec[:, 1] - center[i]
            ang = np.arctan2(x, v)
            ang[0], ang[-1] = 0, np.pi
            order = np.argsort(ang)
            r = np.hypot(x, v)[order]
            a = ang[order]
            aa = np.concatenate([-a[1:4][::-1], a, 2 * np.pi - a[-4:-1][::-1]])
            rr = np.concatenate([r[1:4][::-1], r, r[-4:-1][::-1]])
            R[i] = PchipInterpolator(aa, rr)(th)
        ds = np.linspace(self.s0, self.s1, M)
        T = PchipInterpolator(s, R, axis=0)(ds)
        k = np.ones(M)
        if cap0:
            t = np.clip((ds - self.s0) / cap0, 0, 1)
            k *= np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
        if cap1:
            t = np.clip((self.s1 - ds) / cap1, 0, 1)
            k *= np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
        T = T * k[:, None] + 1e-4
        from scipy.ndimage import gaussian_filter
        T = gaussian_filter(T, (M / 110.0, 0.9), mode=("nearest", "reflect"))
        self.R = spline_filter(T, order=3, mode="mirror")
        dRds = np.gradient(T, ds, axis=0)
        dRdt = np.gradient(T, th, axis=1) / np.maximum(T, 0.01)
        self.K = 1 / np.sqrt(1 + np.clip(dRds, -4, 4) ** 2 + np.clip(dRdt, -4, 4) ** 2)
        self.C = PchipInterpolator(s, center)(ds)
        self.axis = None
        if axis is not None:
            axis = np.asarray(axis, float)
            self.P = np.stack([CubicSpline(s, axis[:, 0])(ds), CubicSpline(s, axis[:, 1])(ds)], 1)
            t = np.gradient(self.P, axis=0)
            t /= np.linalg.norm(t, axis=1)[:, None]
            self.T = t
            self.N = np.stack([-t[:, 1], t[:, 0]], 1)
            self.axis = True

    def eval(self, x, a, b):
        """Straight: a = station coordinate, b = section v. Curved: (a, b) = (f, z)."""
        if self.axis:
            idx = np.empty(len(a), int)
            sub = self.P[::4]
            d2 = (a[:, None] - sub[None, :, 0]) ** 2 + (b[:, None] - sub[None, :, 1]) ** 2
            idx = np.argmin(d2, 1) * 4
            for _ in range(3):
                q = np.stack([a, b], 1) - self.P[idx]
                step = np.sum(q * self.T[idx], 1) / np.linalg.norm(self.P[1] - self.P[0])
                idx = np.clip(idx + np.rint(step).astype(int), 0, self.M - 1)
            q = np.stack([a, b], 1) - self.P[idx]
            along = np.sum(q * self.T[idx], 1)
            step = along / np.linalg.norm(self.P[1] - self.P[0])
            si = np.clip(idx + step, 0, self.M - 1)
            v = np.sum(q * self.N[idx], 1)
            over = np.where((idx == 0) & (along < 0), -along, 0) + np.where(
                (idx == self.M - 1) & (along > 0), along, 0)
        else:
            raw = (a - self.s0) / (self.s1 - self.s0) * (self.M - 1)
            si = np.clip(raw, 0, self.M - 1)
            over = np.maximum(self.s0 - a, 0) + np.maximum(a - self.s1, 0)
            v = b - np.interp(si, np.arange(self.M), self.C)
        ax = np.abs(x)
        th = np.arctan2(ax, v) / np.pi * (self.ANG - 1)
        r = np.hypot(ax, v)
        c = np.stack([si, th])
        R = map_coordinates(self.R, c, order=3, mode="mirror", prefilter=False)
        K = map_coordinates(self.K, c, order=1, mode="nearest")
        d = (r - R) * K
        return np.where(over > 0, np.sqrt(np.maximum(d, 0) ** 2 + over ** 2) + np.minimum(d, 0) * 0, d)


HEAD = {
    -0.050: [(0, -.038), (.032, -.043), (.050, -.063), (.050, -.098), (.040, -.132), (0, -.152)],
    -0.020: [(0, -.016), (.037, -.021), (.061, -.048), (.066, -.097), (.057, -.152), (0, -.187)],
    0.040: [(0, .002), (.040, -.002), (.070, -.024), (.078, -.072), (.082, -.132), (.072, -.192), (.044, -.225), (0, -.218)],
    0.100: [(0, .013), (.044, .008), (.074, -.014), (.085, -.054), (.087, -.112), (.082, -.182), (.060, -.236), (.024, -.252), (0, -.244)],
    0.160: [(0, .019), (.047, .014), (.078, -.007), (.092, -.042), (.091, -.082), (.084, -.142), (.075, -.202), (.049, -.244), (0, -.246)],
    0.220: [(0, .018), (.043, .014), (.071, -.004), (.086, -.038), (.087, -.082), (.078, -.132), (.067, -.187), (.042, -.223), (0, -.227)],
    0.280: [(0, .013), (.037, .009), (.059, -.008), (.073, -.040), (.077, -.080), (.066, -.121), (.054, -.165), (.032, -.196), (0, -.202)],
    0.340: [(0, .008), (.032, .005), (.050, -.011), (.061, -.040), (.065, -.076), (.056, -.111), (.045, -.146), (.026, -.171), (0, -.177)],
    0.400: [(0, .005), (.027, .002), (.041, -.013), (.050, -.044), (.054, -.076), (.050, -.107), (.040, -.138), (.022, -.157), (0, -.162)],
    0.460: [(0, .004), (.026, .001), (.041, -.015), (.050, -.044), (.053, -.076), (.050, -.106), (.040, -.134), (.022, -.151), (0, -.155)],
    0.520: [(0, .002), (.029, -.002), (.048, -.020), (.057, -.049), (.058, -.080), (.052, -.108), (.042, -.134), (.024, -.151), (0, -.155)],
    0.565: [(0, -.006), (.031, -.010), (.051, -.028), (.058, -.056), (.058, -.085), (.051, -.110), (.041, -.134), (.025, -.151), (0, -.156)],
    0.600: [(0, -.021), (.029, -.025), (.047, -.041), (.054, -.065), (.053, -.091), (.046, -.112), (.036, -.131), (.022, -.145), (0, -.149)],
    0.628: [(0, -.042), (.025, -.045), (.040, -.057), (.045, -.077), (.043, -.095), (.035, -.111), (.026, -.124), (.014, -.132), (0, -.134)],
    0.648: [(0, -.057), (.018, -.059), (.029, -.068), (.033, -.080), (.031, -.093), (.024, -.104), (.017, -.111), (.009, -.115), (0, -.116)],
}
_hs = sorted(HEAD)
head_loft = Loft(_hs, [HEAD[s] for s in _hs],
                 [(HEAD[s][0][1] + HEAD[s][-1][1]) / 2 for s in _hs], cap0=0.05, cap1=0.022)

TORSO = {
    -0.900: [(0, 1.345), (.030, 1.335), (.075, 1.29), (.105, 1.23), (.100, 1.16), (.070, 1.11), (.03, 1.09), (0, 1.085)],
    -0.800: [(0, 1.445), (.045, 1.43), (.105, 1.375), (.150, 1.28), (.150, 1.17), (.115, 1.10), (.06, 1.07), (0, 1.06)],
    -0.680: [(0, 1.530), (.060, 1.515), (.145, 1.455), (.200, 1.34), (.205, 1.20), (.175, 1.10), (.10, 1.04), (0, 1.02)],
    -0.520: [(0, 1.572), (.070, 1.558), (.170, 1.495), (.236, 1.39), (.245, 1.23), (.215, 1.10), (.13, 1.00), (0, .970)],
    -0.380: [(0, 1.552), (.070, 1.542), (.165, 1.490), (.245, 1.38), (.262, 1.23), (.225, 1.07), (.14, .955), (0, .918)],
    -0.200: [(0, 1.510), (.075, 1.503), (.175, 1.447), (.255, 1.33), (.280, 1.17), (.252, 1.01), (.16, .900), (0, .866)],
    0.000: [(0, 1.508), (.060, 1.500), (.165, 1.440), (.250, 1.32), (.278, 1.17), (.255, 1.01), (.16, .885), (0, .845)],
    0.180: [(0, 1.568), (.035, 1.555), (.115, 1.480), (.210, 1.35), (.247, 1.19), (.230, 1.03), (.15, .900), (0, .855)],
    0.330: [(0, 1.605), (.028, 1.585), (.085, 1.500), (.165, 1.36), (.212, 1.20), (.200, 1.04), (.12, .910), (0, .872)],
    0.480: [(0, 1.540), (.030, 1.520), (.090, 1.450), (.160, 1.33), (.200, 1.19), (.185, 1.05), (.11, .950), (0, .910)],
    0.620: [(0, 1.420), (.050, 1.400), (.110, 1.340), (.160, 1.25), (.175, 1.15), (.150, 1.05), (.09, .985), (0, .965)],
    0.730: [(0, 1.300), (.050, 1.290), (.090, 1.250), (.115, 1.19), (.115, 1.12), (.095, 1.07), (.05, 1.04), (0, 1.035)],
}
_ts = sorted(TORSO)
torso_loft = Loft(_ts, [TORSO[s] for s in _ts],
                  [(TORSO[s][0][1] + TORSO[s][-1][1]) / 2 for s in _ts], cap0=0.10, cap1=0.10)


def _neck_section(w, up, dn, crest=0.26):
    return [(0, up), (crest * w, up * .93), (.60 * w, up * .62), (.88 * w, up * .24),
            (w, -dn * .15), (.90 * w, -dn * .52), (.58 * w, -dn * .84), (.25 * w, -dn * .97), (0, -dn)]


_neck = [  # f, z, half width, up, down
    (.080, 1.030, .080, .080, .080),
    (.200, 1.120, .130, .180, .150),
    (.330, 1.245, .165, .290, .245),
    (.455, 1.400, .160, .258, .262),
    (.575, 1.555, .135, .220, .222),
    (.680, 1.690, .109, .186, .176),
    (.770, 1.808, .091, .160, .143),
    (.850, 1.898, .078, .132, .122),
    (.930, 1.958, .067, .092, .100),
]
_na = np.array([(a, b) for a, b, *_ in _neck])
_nl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(_na, axis=0), axis=1))])
neck_loft = Loft(_nl, [_neck_section(*n[2:]) for n in _neck], np.zeros(len(_neck)), axis=_na, cap0=.12, cap1=.06)


class Leg:
    """Horizontal sections stacked over z: front edge, back edge, centre x, half width."""

    def __init__(self, rows):
        r = np.array(sorted(rows))
        z = np.linspace(r[0, 0], r[-1, 0], 600)
        I = PchipInterpolator(r[:, 0], r[:, 1:], axis=0)(z)
        from scipy.ndimage import gaussian_filter1d
        I = gaussian_filter1d(I, 4, axis=0, mode="nearest")
        self.z, self.I = z, I
        self.top = r[-1, 0]

    def eval(self, x, f, z):
        zi = np.clip(z, self.z[0], self.z[-1])
        fr, bk, xc, hw = (np.interp(zi, self.z, self.I[:, i]) for i in range(4))
        cf, rf = (fr + bk) / 2, (fr - bk) / 2
        q = np.sqrt(((f - cf) / rf) ** 2 + ((np.abs(x) - xc) / hw) ** 2) + 1e-9
        grad = np.sqrt(((f - cf) / rf ** 2) ** 2 + ((np.abs(x) - xc) / hw ** 2) ** 2) / q + 1e-6
        d = (q - 1) / np.minimum(grad, 1 / np.minimum(rf, hw))
        over = np.maximum(z - self.top, 0)
        return np.where(over > 0, np.sqrt(np.maximum(d, 0) ** 2 + over ** 2), d)


foreleg = Leg([
    (1.12, .640, .330, .140, .090), (1.03, .612, .335, .150, .082), (.95, .580, .345, .154, .074),
    (.85, .549, .368, .154, .063), (.75, .531, .392, .152, .054), (.65, .518, .410, .150, .046),
    (.56, .508, .423, .148, .041), (.50, .513, .420, .147, .045), (.455, .509, .417, .146, .043),
    (.41, .494, .424, .146, .034), (.34, .487, .425, .146, .028), (.26, .487, .423, .146, .028),
    (.215, .494, .411, .146, .034), (.185, .498, .403, .146, .036), (.15, .506, .424, .147, .031),
    (.115, .520, .446, .148, .031), (.085, .538, .455, .148, .040), (.06, .553, .453, .149, .047),
    (.03, .572, .450, .150, .053), (0, .591, .446, .150, .058)])

hindleg = Leg([
    (1.30, -.360, -.780, .115, .120), (1.18, -.345, -.850, .130, .118), (1.08, -.330, -.868, .142, .108),
    (1.00, -.335, -.848, .150, .096), (.92, -.375, -.805, .153, .079), (.82, -.455, -.772, .151, .061),
    (.74, -.540, -.780, .148, .049), (.68, -.605, -.803, .146, .043), (.63, -.648, -.826, .145, .040),
    (.585, -.668, -.806, .145, .042), (.53, -.688, -.790, .145, .037), (.46, -.702, -.785, .145, .031),
    (.36, -.707, -.782, .145, .028), (.26, -.702, -.780, .145, .029), (.215, -.691, -.786, .145, .034),
    (.18, -.685, -.790, .145, .036), (.15, -.672, -.763, .146, .031), (.115, -.655, -.736, .147, .031),
    (.085, -.637, -.730, .147, .039), (.06, -.622, -.733, .148, .045), (.03, -.603, -.737, .149, .051),
    (0, -.585, -.740, .150, .056)])


def ellipsoid(X, f, z, c, r, tilt=0.0):
    """Ellipsoid in (|x|, f, z), tilted in the sagittal plane."""
    x, a, b = X - c[0], f - c[1], z - c[2]
    ct, st = np.cos(tilt), np.sin(tilt)
    a, b = a * ct + b * st, -a * st + b * ct
    q = np.sqrt((x / r[0]) ** 2 + (a / r[1]) ** 2 + (b / r[2]) ** 2) + 1e-9
    g = np.sqrt((x / r[0] ** 2) ** 2 + (a / r[1] ** 2) ** 2 + (b / r[2] ** 2) ** 2) + 1e-9
    return q * (q - 1) / np.maximum(g, 1e-3)


def capsule(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


# --------------------------------------------------------------- eye and ear
EYE_UVX = (0.0775, 0.188, -0.042)
EYE_R = 0.0258
EYE_C = head_point(*EYE_UVX)
EYE_N = head_dir(0.92, 0.27, 0.30)
_a = head_dir(0.0, 0.97, -0.22)
EYE_A = unit(_a - EYE_N * (_a @ EYE_N))          # towards the inner corner
EYE_B = unit(np.cross(EYE_A, EYE_N))
if EYE_B @ HV < 0:
    EYE_B = -EYE_B


def eye_coords(X, p):
    q = np.stack([X, p[:, 1], p[:, 2]], 1) - EYE_C
    return q @ EYE_A, q @ EYE_B, q @ EYE_N


def lid_gap(a, b):
    """Negative inside the almond opening."""
    t = np.where(a > 0, a / 0.0262, a / 0.0225)
    e = np.clip(1 - np.abs(t) ** 2.1, -1.5, 1)
    up = 0.0148 * e
    lo = -0.0104 * e - 0.0016 * np.clip(t, 0, 1)
    return np.maximum(b - up, lo - b)


EAR_L = 0.172
EAR_BASE = head_point(0.051, -0.014, -0.022)
EAR_H = unit([0.20, 0.10, 0.97])
_o = np.array([0.50, 0.86, 0.0])
EAR_O = unit(_o - EAR_H * (_o @ EAR_H))
EAR_S = np.cross(EAR_O, EAR_H)                     # side axis
if EAR_S[0] < 0:
    EAR_S = -EAR_S
_et = np.array([-.2, 0, .12, .33, .55, .75, .88, .96, 1.0, 1.05])
_ew = np.array([.70, .84, .95, 1.0, .90, .66, .40, .20, .08, .03]) * 0.0390
ear_w = PchipInterpolator(_et, _ew)


def ear_coords(X, p):
    q = np.stack([X, p[:, 1], p[:, 2]], 1) - EAR_BASE
    h, s, o = q @ EAR_H, q @ EAR_S, q @ EAR_O
    t = h / EAR_L
    s = s + 0.020 * np.clip(t, 0, 1.2) ** 2.4      # tips turn inwards
    o = o - 0.010 * np.clip(t, 0, 1.2) ** 2
    return t, h, s, o


def ear_field(X, p):
    t, h, s, o = ear_coords(X, p)
    w = ear_w(np.clip(t, -.2, 1.05))
    outer = (np.sqrt((s / w) ** 2 + (o / (.80 * w)) ** 2) - 1) * w * .80
    sh = np.clip((t - .02) / .25, 0, 1)
    wi = np.maximum(w - 0.0062, 1e-3)
    inner = (np.sqrt((s / (wi * .90)) ** 2 + ((o - .42 * w) / (.98 * wi)) ** 2) - 1) * wi * .9
    inner = inner + (1 - sh) * 0.03
    d = smax(outer, -inner, 0.0055)
    d = np.maximum(d, h - EAR_L * 1.0)
    return np.maximum(d, -h - 0.03)


NOS_C = head_point(0.0475, 0.572, -0.050)
NOS_N = head_dir(0.76, 0.52, 0.32)
_a = head_dir(0.10, -0.62, 0.72)
NOS_A = unit(_a - NOS_N * (_a @ NOS_N))
NOS_B = np.cross(NOS_N, NOS_A)


def nostril_coords(X, p):
    q = np.stack([X, p[:, 1], p[:, 2]], 1) - NOS_C
    a, b, n = q @ NOS_A, q @ NOS_B, q @ NOS_N
    return a, b + 9.0 * a * a, n                  # comma bend


def mouth_v(u):
    return -0.1090 + 0.012 * np.sin((u - .50) * 32) - 0.030 * np.clip(u - 0.50, 0, 1)


# ------------------------------------------------------------------ the horse
def body_field(p):
    x, f, z = p.T
    X = np.abs(x)
    d = torso_loft.eval(x, f, z)

    m = (f > -.25)
    n = np.full(len(p), FAR)
    if m.any():
        n[m] = neck_loft.eval(x[m], f[m], z[m])
    d = smin(d, n, 0.13)

    fl = np.where((f > .1) & (z < 1.35), foreleg.eval(x, f, z), FAR)
    d = smin(d, fl, 0.075)
    hl = np.where((f < -.1) & (z < 1.55), hindleg.eval(x, f, z), FAR)
    d = smin(d, hl, 0.085)

    def add(c, r, tilt, k):
        nonlocal d
        d = smin(d, ellipsoid(X, f, z, c, r, tilt), k)

    if z.max() > .55:
        add((.128, .520, 1.200), (.085, .115, .215), .42, .06)      # shoulder / deltoid
        add((.150, .400, 1.060), (.080, .125, .105), .55, .05)      # triceps
        add((.068, .660, 1.120), (.068, .085, .115), .15, .035)     # pectorals
        add((.150, -.560, 1.365), (.105, .200, .125), -.30, .06)    # gluteals
        add((.190, -.400, 1.415), (.045, .060, .050), 0, .10)       # point of hip
        add((.130, -.755, 1.175), (.085, .095, .200), -.10, .05)    # hamstrings
        add((.160, -.450, 1.110), (.085, .125, .150), -.45, .06)    # quadriceps
        add((.158, -.370, 1.000), (.050, .050, .055), 0, .04)       # stifle
    # neck muscles and jugular channel
        add((.062, .690, 1.665), (.045, .230, .062), .93, .05)      # brachiocephalic
        add((.040, .610, 1.710), (.050, .280, .070), .88, .05)      # splenius
    return d


def hoof_floor(d, z):
    return smax(d, -z, 0.006)


def head_field(p):
    x, u, v = to_head(p)
    X = np.abs(x)
    d = head_loft.eval(x, u, v)

    def add(c, r, tilt, k):
        nonlocal d
        d = smin(d, ellipsoid(X, u, v, c, r, tilt), k)

    def cut(c, r, tilt, k):
        nonlocal d
        d = smax(d, -ellipsoid(X, u, v, c, r, tilt), k)

    add((.056, .115, -.160), (.030, .092, .086), .28, .030)         # masseter
    add((.0605, .187, -.047), (.0385, .046, .031), 0, .040)           # orbit
    add((.058, .160, -.018), (.024, .046, .014), -.20, .045)        # supraorbital arch
    P = np.stack([X, u, v], 1)
    d = smin(d, capsule(P, (.076, .215, -.086), (.053, .370, -.082), .0095, .0050), .030)  # facial crest
    d = smin(d, capsule(P, (.076, .070, -.044), (.085, .150, -.060), .0090, .0100), .034)  # zygomatic arch
    add((.027, .606, -.078), (.026, .036, .028), .3, .020)          # upper lip pads
    add((.000, .580, -.136), (.031, .034, .023), -.1, .018)         # chin
    # nostril flare
    a, b, n = nostril_coords(X, p)
    q = np.sqrt((a / .033) ** 2 + (b / .0245) ** 2 + (n / .0145) ** 2) + 1e-9
    d = smin(d, (q - 1) * .013, .014)
    q = np.sqrt((a / .0225) ** 2 + (b / .0128) ** 2 + ((n + .004) / .034) ** 2) + 1e-9
    d = smax(d, -(q - 1) * .0100, .0055)
    # temporal hollow above the eye and the hollow in front of the crest
    d = d + .0032 * np.exp(-((X - .072) / .02) ** 2 - ((u - .108) / .022) ** 2 - ((v + .012) / .018) ** 2)
    d = d + .0022 * np.exp(-((X - .055) / .03) ** 2 - ((u - .310) / .050) ** 2 - ((v + .048) / .016) ** 2)
    return d


def eye_detail(d, p):
    X = np.abs(p[:, 0])
    a, b, n = eye_coords(X, p)
    near = (a * a + b * b + n * n) < .075 ** 2
    if not near.any():
        return d
    a, b, n = a[near], b[near], n[near]
    e = d[near]
    r = np.sqrt(a * a + b * b + n * n)
    e = smin(e, r - (EYE_R + .0030), .022)
    g = lid_gap(a, b)
    front = smoothstep(0, .012, n)
    e = e - .0011 * gauss(g - .0022, .0020) * front                       # lid margin
    e = e + .0020 * gauss(g - .0078, .0021) * front * smoothstep(-.004, .008, b)
    e = e + .0011 * gauss(g - .0135, .0026) * front * smoothstep(0, .010, b)
    e = e + .0013 * gauss(g - .0072, .0022) * front * smoothstep(.002, -.006, b)
    e = e + .0008 * gauss(g - .0125, .0024) * front * smoothstep(.002, -.006, b)
    e = smax(e, -np.maximum(g, -n + .001), .0018)
    d = d.copy()
    d[near] = e
    return d


def mouth_detail(d, p):
    x, u, v = to_head(p)
    m = (u > .44) & (u < .70)
    if not m.any():
        return d
    X, u, v, e = np.abs(x[m]), u[m], v[m], d[m]
    w = smoothstep(.492, .512, u)
    mv = mouth_v(u)
    e = e + .0058 * gauss(v - mv, .0021) * w
    e = e - .0020 * (gauss(v - mv - .0075, .0050) + gauss(v - mv + .0075, .0050)) * w
    # folds at the corner of the mouth
    for k, du in enumerate((.000, .009, .019)):
        cu = .497 - du + .35 * np.abs(v + .104)
        e = e + (.0018 - .0004 * k) * gauss(u - cu, .0021) * gauss(v + .106, .015) * smoothstep(.02, .035, X)
    # chin groove
    e = e + .0040 * gauss(u - .532, .010) * gauss(v + .150, .014)
    # wrinkles running from the nostril
    for k in range(4):
        cu = .535 - .011 * k - .30 * (v + .055)
        e = e + .0007 * gauss(u - cu, .0022) * gauss(v + .050, .016) * smoothstep(.025, .04, X)
    # philtrum
    e = e + .0014 * gauss(X, .0035) * smoothstep(.59, .615, u) * smoothstep(-.098, -.080, v)
    d = d.copy()
    d[m] = e
    return d


# veins: polylines in head space (|x| is ignored, they ride on the surface)
FACE_VEINS = [
    ([(.500, -.052), (.450, -.060), (.400, -.066), (.350, -.074), (.318, -.092), (.292, -.125), (.262, -.160), (.236, -.196)], .0032, .0022),
    ([(.350, -.074), (.318, -.058), (.285, -.048), (.255, -.044), (.225, -.052)], .0026, .0016),
    ([(.400, -.066), (.385, -.044), (.372, -.022), (.350, -.006)], .0024, .0013),
    ([(.236, -.196), (.205, -.200), (.160, -.186), (.120, -.160), (.095, -.128)], .0028, .0012),
    ([(.292, -.125), (.330, -.128), (.375, -.122), (.420, -.118)], .0024, .0013),
    ([(.500, -.052), (.522, -.034), (.532, -.018)], .0024, .0012),
    ([(.262, -.110), (.225, -.112), (.185, -.100)], .0024, .0012),
]


def _line(a, b, pts, w):
    """Gaussian ridge around a spline, fading out at both ends."""
    pts = np.asarray(pts, float)
    t = np.linspace(0, 1, len(pts))
    tt = np.linspace(0, 1, 90)
    c = np.stack([CubicSpline(t, pts[:, 0])(tt), CubicSpline(t, pts[:, 1])(tt)], 1)
    lo, hi = c.min(0) - 3 * w, c.max(0) + 3 * w
    out = np.zeros(len(a))
    m = (a > lo[0]) & (a < hi[0]) & (b > lo[1]) & (b < hi[1])
    if m.any():
        q = np.stack([a[m], b[m]], 1)
        d2 = ((q[:, None] - c[None]) ** 2).sum(2)
        i = d2.argmin(1)
        j = np.clip(i, 1, len(c) - 2)
        T = c[j + 1] - c[j - 1]
        s = np.clip(np.sum((q - c[j]) * T, 1) / np.sum(T * T, 1), -.5, .5)
        r2 = ((q - c[j] - s[:, None] * T) ** 2).sum(1)
        u = (j + 2 * s) / (len(c) - 1)
        out[m] = np.exp(-r2 / w ** 2) * smoothstep(0, .28, u) * smoothstep(1, .72, u)
    return out


def skin_detail(d, p):
    x, f, z = p.T
    X = np.abs(x)
    _, u, v = to_head(p)
    out = d.copy()
    m = (u > .05) & (u < .58) & (v > -.24) & (X > .015)
    if m.any():
        for pts, w, h in FACE_VEINS:
            out[m] -= .62 * h * _line(u[m], v[m], pts, w * 1.35)
    # jugular groove
    m = (z > 1.25) & (f > .5) & (u < .1)
    if m.any():
        g = _line(f[m], z[m], [(.835, 1.755), (.790, 1.655), (.745, 1.545), (.705, 1.430), (.680, 1.330)], .016)
        out[m] += .0080 * g * smoothstep(.02, .05, X[m])
    # muscle separations on the body
    lines = [
        ([(.330, 1.500), (.440, 1.380), (.560, 1.260), (.655, 1.170)], .026, -.0045),   # scapular spine
        ([(.300, 1.480), (.268, 1.330), (.280, 1.190), (.330, 1.040)], .034, .0100),    # behind the shoulder
        ([(.480, 1.270), (.420, 1.150), (.400, 1.050), (.430, .960)], .024, .0055),
        ([(-.310, 1.360), (-.410, 1.240), (-.465, 1.120), (-.450, .980)], .036, .0080),
        ([(-.640, 1.450), (-.705, 1.290), (-.695, 1.130), (-.640, .960)], .024, .0065),
        ([(-.765, 1.370), (-.805, 1.220), (-.775, 1.080), (-.700, .920)], .020, .0040),
        ([(.250, .990), (.100, .965), (-.080, .970), (-.260, 1.030)], .009, -.0022),    # thoracic vein
    ]
    side = smoothstep(.055, .125, X)
    m = (z > .8) & (z < 1.7) & (f < .8) & (X > .055)
    if m.any():
        for pts, w, h in lines:
            out[m] += h * _line(f[m], z[m], pts, w) * side[m]
        rib = .5 + .5 * np.cos((f[m] + .10 * (z[m] - 1.2)) * 2 * np.pi / .058)
        out[m] += .0007 * rib * gauss(f[m] + .02, .17) * gauss(z[m] - 1.16, .14)
    # sternum split between the pectorals
    m = (f > .45) & (z < 1.5) & (z > .8)
    if m.any():
        out[m] += .012 * gauss(X[m], .017) * gauss(z[m] - 1.13, .095) * smoothstep(.45, .62, f[m])
    # tendons and joints
    m = (z < .62)
    if m.any():
        fb = f[m]
        front = fb > 0
        out[m] += .0040 * gauss(np.where(front, fb - .447, fb + .762), .0055) * smoothstep(.20, .25, z[m]) * smoothstep(.45, .38, z[m]) * smoothstep(.0, .02, np.abs(X[m] - .146))
        out[m] += .0022 * gauss(z[m] - .083, .0035)                                       # coronary band
        ring = np.cos((z[m] + .0) * 2 * np.pi / .011)
        out[m] += .0005 * ring * smoothstep(.078, .070, z[m])
    return out


def field(p):
    p = np.asarray(p, float)
    z = p[:, 2]
    f = p[:, 1]
    d = body_field(p)
    d = hoof_floor(d, z)
    hm = (z > 1.40) & (f > .68)
    if hm.any():
        q = p[hm]
        h = head_field(q)
        _, u, v = to_head(q)
        k = .016 + .030 * smoothstep(-.10, .02, v)
        e = smin(d[hm], h, k)
        ear = ear_field(np.abs(q[:, 0]), q)
        e = smin(e, ear, .026)
        e = eye_detail(e, q)
        e = mouth_detail(e, q)
        d[hm] = e
    return skin_detail(d, p)


def gradient(p, h=4e-4):
    g = np.empty_like(p)
    for i in range(3):
        o = np.zeros(3)
        o[i] = h
        g[:, i] = (field(p + o) - field(p - o)) / (2 * h)
    return g
