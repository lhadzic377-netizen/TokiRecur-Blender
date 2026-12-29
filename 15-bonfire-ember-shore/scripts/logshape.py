"""Shape of every piece of wood. Shared by the physics settle, the fire solver and the final mesh. Metres."""
import numpy as np

SEED = 4127


def specs():
    rng = np.random.default_rng(SEED)
    out = []

    def add(kind, length, r0, r1, bend, at, aim, roll=None):
        aim = np.asarray(aim, float)
        out.append(dict(id=len(out), kind=kind, length=float(length), r0=float(r0), r1=float(r1), bend=float(bend),
                        at=[float(v) for v in at], aim=[float(v) for v in aim / np.linalg.norm(aim)],
                        roll=float(rng.uniform(0, 2 * np.pi) if roll is None else roll), seed=int(rng.integers(1 << 30))))
    # A loose crib of split logs holds the heart of the fire.
    for layer in range(4):
        a = .35 + layer * np.pi / 2 + rng.normal(0, .16)
        d, s = np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0])
        for k in ((-1, 1) if layer % 2 else (-1.1, 0, 1.1)):
            c = s * k * .24 + d * rng.normal(0, .05)
            r = rng.uniform(.070, .092)
            add('split', rng.uniform(.95, 1.25), r, r * .93, .02, (c[0], c[1], .12 + layer * .185), d + [0, 0, rng.normal(0, .02)])
    # Longer pieces lean in from all sides, unevenly.
    n = 15
    for i in range(n):
        a = i * 2 * np.pi / n + rng.normal(0, .13)
        drift = i % 3 != 0
        L = rng.uniform(1.05, 1.62)
        foot, tip = rng.uniform(.74, .92), rng.uniform(-.02, .12)
        base = np.array([np.cos(a) * foot, np.sin(a) * foot, .10])
        rise = np.sqrt(max(.2, L ** 2 - (foot - tip) ** 2)) * .86
        top = np.array([np.cos(a + .5) * tip, np.sin(a + .5) * tip, .10 + rise])
        r = rng.uniform(.034, .055) if drift else rng.uniform(.048, .068)
        add('drift' if drift else 'split', L, r, r * rng.uniform(.45, .7) if drift else r * .9,
            rng.uniform(.03, .07) if drift else .015, (base + top) / 2 + [0, 0, .05], top - base)
    # Spent ends and twigs that have rolled clear.
    for i in range(11):
        a, d = rng.uniform(0, 2 * np.pi), rng.uniform(.98, 1.45)
        r = rng.uniform(.016, .038)
        t = a + np.pi / 2 + rng.normal(0, .7)
        add('drift', rng.uniform(.30, .75), r, r * .6, rng.uniform(.03, .09), (np.cos(a) * d, np.sin(a) * d, .12 + .05 * (i % 3)),
            (np.cos(t), np.sin(t), rng.normal(0, .08)))
    return out


def centre(spec, u):
    """Centre line in log space: long axis z, u from 0 (thick end) to 1."""
    r = np.random.default_rng(spec['seed'])
    p = r.uniform(0, 2 * np.pi, 6)
    b, L = spec['bend'], spec['length']
    u = np.asarray(u, float)
    x = b * (np.sin(np.pi * u * 1.1 + p[0]) - np.sin(p[0])) + .30 * b * np.sin(2 * np.pi * u * 1.7 + p[1])
    y = b * (np.sin(np.pi * u * .9 + p[2]) - np.sin(p[2])) + .30 * b * np.sin(2 * np.pi * u * 1.4 + p[3])
    x, y = x - x.mean() if x.ndim else x, y - y.mean() if y.ndim else y
    return np.stack([x, y, (u - .5) * L], -1)


def radius(spec, u, phi):
    """Coarse radius (no bark detail) at u along and phi around."""
    r = np.random.default_rng(spec['seed'] + 1)
    u, phi = np.broadcast_arrays(np.asarray(u, float), np.asarray(phi, float))
    base = spec['r0'] + (spec['r1'] - spec['r0']) * u
    if spec['kind'] == 'split':
        # A round log cut by two or three axe faces.
        cut = np.full(u.shape, 9.)
        a0 = r.uniform(0, 2 * np.pi)
        for k, (da, d) in enumerate([(0, r.uniform(.25, .45)), (r.uniform(1.5, 2.0), r.uniform(.45, .7))]):
            lean = r.normal(0, .10)
            c = np.cos(phi - a0 - da)
            cut = np.minimum(cut, np.where(c > .05, (d + lean * (u - .5)) / np.maximum(c, .05), 9.))
        k = .06
        m = np.minimum(1., cut)
        return base * 1.12 * np.maximum(m - k * np.exp(-((1 - cut) / k) ** 2), .15)
    lump = 1 + .10 * np.sin(3 * phi + r.uniform(0, 6) + 4 * u) + .08 * np.sin(2 * phi - 7 * u + r.uniform(0, 6))
    for _ in range(3):      # knots where side branches broke off
        ku, kp = r.uniform(.1, .9), r.uniform(0, 2 * np.pi)
        d = (np.angle(np.exp(1j * (phi - kp))) / .55) ** 2 + ((u - ku) * spec['length'] / .05) ** 2
        lump = lump + .28 * np.exp(-d)
    return base * lump * (1 - .35 * np.clip((u - .93) / .07, 0, 1) ** 2)


def shell(spec, nu, nphi):
    u = np.linspace(0, 1, nu)
    phi = np.arange(nphi) * 2 * np.pi / nphi
    U, P = np.meshgrid(u, phi, indexing='ij')
    R = radius(spec, U, P)
    c = centre(spec, u)[:, None]
    return c + np.stack([R * np.cos(P), R * np.sin(P), np.zeros_like(R)], -1), U, P
