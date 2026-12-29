"""Makes the soundtrack from scratch: everything here is noise, sine waves and filters. Writes a 48 kHz stereo WAV."""
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt, sosfiltfilt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import timeline as T

SR, DUR = 48000, 24.
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(77)
cam = dict(np.load(HERE.parent / 'cache' / 'camera.npz'))
h = np.interp(t, cam['t'], cam['h'])


def noise(n=N):
    return rng.normal(0, 1, n)


def band(x, lo=None, hi=None, order=2):
    if lo and hi:
        s = butter(order, [lo, hi], 'band', fs=SR, output='sos')
    elif lo:
        s = butter(order, lo, 'high', fs=SR, output='sos')
    else:
        s = butter(order, hi, 'low', fs=SR, output='sos')
    return sosfilt(s, x)


def unit(x):
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


def env(*keys):
    return T.curve(*keys)(t)


def slow(rate, seed):
    r = np.random.default_rng(seed)
    k = r.normal(0, 1, int(DUR * rate) + 4)
    return np.interp(t * rate, np.arange(len(k)), k)


def pan(x, p):
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.2


def place(mix, x, at, gain=1., p=0.):
    i = int(at * SR)
    x = pan(x * gain, p)
    a, b = max(i, 0), min(i + len(x), len(mix))
    if b > a:
        mix[a:b] += x[a - i:b - i]


def sweep_low(x, cut):
    """Low-pass whose cutoff moves, by blending fixed filters."""
    f = np.array([90, 180, 360, 720, 1440, 2880, 5760, 11500.])
    y = np.stack([band(x, hi=c) for c in f])
    u = np.interp(np.log(np.clip(cut, f[0], f[-1])), np.log(f), np.arange(len(f)))
    i = np.minimum(u.astype(int), len(f) - 2); w = u - i
    k = np.arange(len(x))
    return y[i, k] * (1 - w) + y[i + 1, k] * w


def room(x, sec, hi, seed):
    r = np.random.default_rng(seed)
    n = int(sec * SR)
    ir = np.stack([band(r.normal(0, 1, n) * np.exp(-np.arange(n) / SR * 5 / sec), 40, hi) for _ in range(2)], 1)
    ir /= np.sqrt((ir ** 2).sum(0))
    return np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)


def bubble(r, rise=.25, dur=None):
    """A bubble rings at a pitch set by its radius, bending up as it lets go."""
    f = 3.26 / r
    d = dur or np.clip(.012 + r * 9, .015, .11)
    n = int(d * 3.2 * SR)
    s = np.arange(n) / SR
    return np.sin(2 * np.pi * f * (s + rise * s ** 2 / (2 * d))) * np.exp(-s / d) * np.minimum(s / .0012, 1)


# --- how wet the ears are: 0 in air, 1 under water. Ears sit a little below the eyes.
wet = np.clip((-(h - .045)) / .05, 0, 1)
wet = sosfiltfilt(butter(1, 14, 'low', fs=SR, output='sos'), wet).clip(0, 1)
dry = 1 - wet

# ================================================================ the storm
air = np.zeros((N, 2))
for ch, s in ((0, 1), (1, 2)):
    gust = .75 + .25 * slow(.8, 10 + s)
    low = unit(band(noise(), 60, 300)) * .6
    howl = unit(band(noise(), 480, 640, 1)) * (.5 + .5 * slow(1.1, 20 + s)).clip(0) * .32 + unit(band(noise(), 900, 1150, 1)) * (.4 + .6 * slow(1.5, 30 + s)).clip(0) * .16
    air[:, ch] += (low + howl) * gust * .085
    air[:, ch] += unit(band(noise(), 2200, 9000)) * .030 * (1 + .25 * slow(1.7, 40 + s))
    swell = np.interp(t, cam['t'], np.gradient(cam['surf'][:, 0]))
    swell = swell / np.abs(swell).max()
    air[:, ch] += unit(band(noise(), 120, 1400)) * (.055 + .05 * swell.clip(-1, 1)) * (1 + .3 * slow(2.3, 50 + s))
# Rain ticking on the glass, right in front of the face.
for _ in range(330):
    at = rng.uniform(0, 7.2)
    n = int(.012 * SR); s = np.arange(n) / SR
    f = rng.uniform(1700, 4800)
    x = (np.sin(2 * np.pi * f * s) * .5 + rng.normal(0, 1, n) * .5) * np.exp(-s / rng.uniform(.0012, .0035))
    place(air, x, at, .055 * rng.gamma(1.4, .7), rng.uniform(-.8, .8))
# Slaps of water against the mask as it dips.
for at, g, d in ((3.05, .10, .25), (5.35, .12, .3), (6.08, .30, .28), (6.42, .22, .25), (6.72, .34, .35)):
    n = int(1.1 * SR); s = np.arange(n) / SR
    x = band(rng.normal(0, 1, n), 180, 3800) * np.minimum(s / .02, 1) * np.exp(-s / d)
    place(air, unit(x) * np.exp(-s / d) , at, g * .5, rng.uniform(-.3, .3))


def thunder(at, gain, bright, length, seed):
    r = np.random.default_rng(seed)
    n = int(length * SR); s = np.arange(n) / SR
    rolls = sum(np.exp(-((s - c) / w) ** 2) * a for c, w, a in zip(np.sort(r.uniform(.05, length * .55, 9)), r.uniform(.08, .4, 9), r.uniform(.3, 1, 9)))
    x = band(r.normal(0, 1, n), 28, 140) * 1.2 + band(r.normal(0, 1, n), 140, bright) * .35 * np.exp(-s / 1.1)
    return unit(x) * rolls * np.minimum((length - s) / 1.5, 1).clip(0) * gain, at


for x, at in (thunder(-.6, .16, 500, 4., 3), thunder(3.05, .34, 1100, 4.6, 4)):
    place(air, x, at, 1., -.25)


def breath(dur, kind, seed):
    """Air through a mouthpiece: two throat resonances over a hiss."""
    r = np.random.default_rng(seed)
    n = int(dur * SR); s = np.arange(n) / n
    x = r.normal(0, 1, n)
    if kind == 'in':
        y = unit(band(x, 900, 1500, 1)) * .8 + unit(band(x, 2300, 3600, 1)) * .55 + unit(band(x, 350, 600, 1)) * .3
        e = np.sin(np.pi * s ** .75) ** 1.1
    else:
        y = unit(band(x, 380, 800, 1)) * 1. + unit(band(x, 1200, 2000, 1)) * .45
        e = np.sin(np.pi * s ** .5) ** 1.3
    return y * e


body = np.zeros((N, 2))
for at, d, k, g in ((.35, .95, 'in', .055), (1.45, 1.1, 'out', .05), (2.75, .8, 'in', .06), (3.65, .95, 'out', .055), (4.65, .6, 'in', .065), (5.3, .5, 'out', .055), (5.82, .36, 'in', .12)):
    place(body, breath(d, k, int(at * 100)), at, g)

# ================================================================ under water
sea = np.zeros((N, 2))
deep = env((5.5, .6), (7.5, 1), (13, .85), (18, .55), (20.3, .16), (21.3, .13), (22.0, .30), (23.0, .7), (24, .7))
for ch, s in ((0, 5), (1, 6)):
    sea[:, ch] += unit(band(noise(), 24, 85)) * .085 * (1 + .30 * slow(.45, 60 + s)) * deep
    sea[:, ch] += unit(band(noise(), 85, 340)) * .034 * (1 + .35 * slow(.7, 70 + s)) * deep
    sea[:, ch] += unit(band(noise(), 340, 1200)) * .0055 * (1 + .3 * slow(1.1, 80 + s)) * deep
# A slow chord you feel more than hear.
drone = sum(np.sin(2 * np.pi * f * t + p + 1.5 * np.sin(2 * np.pi * r * t)) * a for f, p, r, a in ((41.2, 0, .07, 1.), (43.0, 1, .05, .7), (61.7, 2, .09, .45), (87.3, 3, .06, .22), (92.6, .5, .08, .16)))
sea += pan(drone * .030 * env((7, 0), (11, .7), (16, 1), (20, .55), (21.3, .3), (22.6, 1.4), (24, 1.4)), 0)
# Thunder from the second strike arrives after the water has closed over.
x, _ = thunder(0, .10, 260, 5., 9)
place(sea, band(x, hi=190), 8.0, 1.)
# Going under: a roar of water, then thousands of ringing bubbles thinning out.
n = int(2.4 * SR); s = np.arange(n) / SR
for p in (-.6, .6):
    place(sea, unit(band(rng.normal(0, 1, n), 60, 900)) * np.minimum(s / .10, 1) * np.exp(-s / .42), 6.86, .26, p)
    place(sea, unit(band(rng.normal(0, 1, n), 700, 3500)) * np.minimum(s / .06, 1) * np.exp(-s / .22), 6.92, .09, p)
for _ in range(1500):
    at = 6.9 + rng.gamma(1.5, .42)
    r = .0009 + rng.gamma(1.4, .0010)
    place(sea, bubble(r, rng.uniform(.1, .5)), at, rng.uniform(.1, 1) * .036 * np.exp(-(at - 6.9) * .35), rng.uniform(-.9, .9))
for b0, count, g in [(b, 150, 1.) for b in T.BREATHS] + [(T.STARTLE, 60, .9)]:
    n = int(1.3 * SR); s = np.arange(n) / SR
    rumble = unit(band(rng.normal(0, 1, n), 90, 420)) * np.sin(np.pi * (s / 1.3) ** .6) * (.6 + .4 * np.sin(2 * np.pi * 17 * s + 3 * np.sin(9 * s)))
    place(sea, rumble, b0, .050 * g * (count / 150) ** .5)
    for _ in range(count):
        at = b0 + rng.uniform(0, 1.15) ** 1.1
        r = .0016 + rng.gamma(1.8, .0017)
        place(sea, bubble(r, rng.uniform(.2, .7)), at, rng.uniform(.15, 1) * .060 * g, rng.normal(0, .35))
# Slow inhales inside the mask, fainter each time; the last one is held.
for at, d, g in ((10.4, 1.05, .026), (13.35, 1.05, .022), (16.0, .9, .018), (17.9, .38, .034)):
    place(sea, band(breath(d, 'in', int(at * 10)), hi=1900), at, g)
# The school bolts.
for _ in range(38):
    at = T.SCATTER + rng.uniform(0, .20); n = int(rng.uniform(.05, .16) * SR); s = np.arange(n) / n
    x = unit(band(rng.normal(0, 1, n), 150, 900)) * np.sin(np.pi * s) ** 2 * (.5 + .5 * np.sin(2 * np.pi * 26 * s * n / SR))
    place(sea, x, at, .055, rng.uniform(-.2, .8))
# Heartbeat, quickening once something has moved out there.
beat, k = 14.2, 0
while beat < 23.0:
    rate = float(np.interp(beat, [14, 17, 17.4, 19.2, 21, 22.6], [56, 60, 82, 78, 92, 128]))
    g = float(np.interp(beat, [14, 16.8, 17.4, 19.6, 21.3, 23], [.03, .05, .12, .13, .20, .24]))
    for off, gg, f0 in ((0, 1., 62), (.17 * 75 / max(rate, 75) + .02, .62, 74)):
        n = int(.26 * SR); s = np.arange(n) / SR
        x = np.sin(2 * np.pi * (f0 * s - 60 * s ** 2)) * np.exp(-s / .055) * np.minimum(s / .004, 1)
        x += .30 * band(rng.normal(0, 1, n), 110, 260) * np.exp(-s / .02)
        place(sea, x, beat + off, g * gg)
    beat += 60 / rate
# Something big goes by on the right.
n = int(2.3 * SR); s = np.arange(n) / SR
b = np.exp(-((s - 1.0) / .46) ** 2)
x = unit(band(rng.normal(0, 1, n), 35, 130)) * b * .13 + unit(band(rng.normal(0, 1, n), 130, 420)) * b ** 2 * .045
place(sea, x * (1 + .35 * np.sin(2 * np.pi * 2.0 * s)), 18.35, 1., np.linspace(1., .35, n))

# ================================================================ the attack
att = np.zeros((N, 2))
r = np.clip((t - 21.55) / (T.HIT - 21.55), 0, 1)
gate = (t > 21.5) & (t < T.CUT)
glide = np.cumsum(27 + 34 * r ** 2.2) / SR
att += pan((np.sin(2 * np.pi * glide) + .45 * np.sin(2 * np.pi * glide * 2.02) + .22 * np.sin(2 * np.pi * glide * 3.05)) * r ** 2.0 * .16 * gate, 0)
for ch in (0, 1):
    rush = sweep_low(noise(), 110 + 5200 * np.clip((t - 22.0) / 1.05, 0, 1) ** 3.0)
    att[:, ch] += unit(rush) * .15 * np.clip((t - 21.9) / (T.HIT - 21.9), 0, 1) ** 2.6 * gate
# Strained low cry under the rush: a rough, falling cluster.
u = np.clip((t - 22.35) / .75, 0, 1)
cry = sum(np.sign(np.sin(2 * np.pi * np.cumsum(f * (1 + .10 * u + .012 * slow(17, i))) / SR)) for i, f in enumerate((73.4, 77.8, 110.9, 116.5)))
att += pan(band(band(cry, 90, 700), hi=900) * .030 * u ** 2 * gate, 0)
# Hit: water slam, bone crack, sub drop and a torn shriek of a chord. Then nothing.
n = int(.62 * SR); s = np.arange(n) / SR
slam = np.stack([unit(band(rng.normal(0, 1, n), 45, 5500)) * np.exp(-s / .17) for _ in range(2)], 1) * .85
sub = np.sin(2 * np.pi * np.cumsum(38 + 85 * np.exp(-s / .05)) / SR) * np.exp(-s / .32) * 1.0
crack = np.zeros(n)
for d, g in ((0, 1.), (.011, .7), (.026, .85), (.047, .4)):
    k = int(d * SR); crack[k:] += (band(rng.normal(0, 1, n - k), 900, 7000) * np.exp(-s[:n - k] / .0055)) * g
shriek = sum(np.sin(2 * np.pi * f * s * (1 - .05 * s) + 2.6 * np.sin(2 * np.pi * f * .503 * s)) for f in (311, 329, 466, 494, 698, 739)) * np.minimum(s / .004, 1) * np.exp(-s / .5)
i = int((T.HIT - .03) * SR)
hit = slam + (sub * 1.1 + crack * .8 + shriek * .10)[:, None]
att[i:i + int(.04 * SR)] *= np.linspace(1, .25, int(.04 * SR))[:, None]; att[i + int(.04 * SR):] *= .25    # the rush gets out of the way
att[i:i + n] += hit[:N - i] * .72

# ================================================================ mix
mix_air = np.stack([sweep_low(air[:, c] + body[:, c], 11000 * dry ** 3 + 150) for c in (0, 1)], 1) * (dry ** .6 * .92 + .08)[:, None]
out_gate = env((22.8, 1), (24, 1))
under = sea + room(sea, 1.6, 700, 8) * .22
under = np.stack([band(under[:, c], hi=3400, order=1) for c in (0, 1)], 1) * (wet ** .8)[:, None]
calm = env((0, .46), (6, .46), (7, .50), (12, .46), (18, .42), (20, .34), (21.4, .30), (22.6, .42), (24, .42))[:, None]
mix = (mix_air + under) * calm + att
# The cut is a cut: 6 ms and gone.
mix *= np.clip((T.CUT + .006 - t) / .006, 0, 1)[:, None]
# One last bubble in the dark.
last = np.zeros((N, 2))
place(last, bubble(.0060, .55, .070), 23.63, .16, .05); place(last, bubble(.0035, .6, .04), 23.76, .05, .12)
mix += last + room(last, .9, 1500, 2) * .30
mix *= np.minimum(t / .25, 1)[:, None] * np.minimum((DUR - t) / .02, 1)[:, None]
mix = np.stack([band(mix[:, c], lo=22) for c in (0, 1)], 1)

GAIN = 1.25
mix *= GAIN
mix = np.tanh(mix * .92) / np.tanh(.92)                       # soft ceiling, only the hit reaches it
peak = np.abs(resample_poly(mix, 4, 1, axis=0)).max()
mix *= 10 ** (-1.0 / 20) / peak
wavfile.write(HERE.parent / 'Below_the_Swell_soundtrack.wav', SR, (mix * 32767 + rng.uniform(-.5, .5, mix.shape)).round().clip(-32768, 32767).astype(np.int16))
for a, b, name in ((0, 6, 'storm'), (6, 8, 'going under'), (8, 13, 'surface'), (13, 18, 'down'), (18, 20, 'pass'), (20, 21.5, 'silence'), (21.5, 23, 'rush'), (23.05, 23.3, 'hit'), (23.35, 24, 'after')):
    x = mix[int(a * SR):int(b * SR)]
    print(f'{name:12s} rms {20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9):6.1f} dB  peak {20 * np.log10(np.abs(x).max() + 1e-9):6.1f} dB')
print('loudest moment', round(float(np.convolve((mix ** 2).sum(1), np.ones(960) / 960, 'same').argmax() / SR), 3), 's')
