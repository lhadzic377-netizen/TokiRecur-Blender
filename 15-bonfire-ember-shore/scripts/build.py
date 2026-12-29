"""Builds Ember Shore. blender.sh --python build.py -- Ember_Shore.blend   (metres)"""
import json
import sys
from math import pi, radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from logshape import centre, shell  # noqa: E402

assert bpy.app.background and not bpy.data.filepath
LOOP, SHIFT = 240, 98
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = 'Ember Shore'
rng = np.random.default_rng(1207)
MODE = 'full' if (root / 'maps' / 'light_full.npz').exists() else 'test'
VDB = root / 'fire' if (root / 'fire' / 'fire_0240.vdb').exists() else Path('/tmp/bonfire/vdb')


# ---------------------------------------------------------------- helpers
def collection(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


FIRE, WOOD, SHORE, LIGHT = (collection(n) for n in ('Fire', 'Wood', 'Shore', 'Light'))


def add(name, data, coll):
    o = bpy.data.objects.new(name, data)
    coll.objects.link(o)
    return o


def mesh(name, v, f, mat=None):
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set('vertex_index', f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set('loop_start', np.arange(0, f.size, f.shape[1], dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(f), bool))
    if mat:
        me.materials.append(mat)
    return me


def attribute(me, name, values, kind='FLOAT'):
    me.attributes.new(name, kind, 'POINT').data.foreach_set('vector' if kind == 'FLOAT_VECTOR' else 'value', np.asarray(values).ravel())


class Tree:
    def __init__(self, t, keep=False):
        self.t = t
        if not keep:
            t.nodes.clear()

    def __call__(self, kind, inputs=None, out=0, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n if out is None else n.outputs[out]

    def math(self, op, a, b=0.0, clamp=False):
        return self('ShaderNodeMath', {0: a, 1: b}, operation=op, use_clamp=clamp)

    def map(self, x, a, b, c=0.0, d=1.0, smooth=True):
        return self('ShaderNodeMapRange', {0: x, 1: a, 2: b, 3: c, 4: d}, clamp=True, interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')

    def mix(self, t, a, b):
        return self('ShaderNodeMixRGB', {0: t, 1: a if isinstance(a, bpy.types.NodeSocket) else (*a, 1), 2: b if isinstance(b, bpy.types.NodeSocket) else (*b, 1)})

    def attr(self, name, kind='GEOMETRY', out='Fac'):
        n = self('ShaderNodeAttribute', None, None, attribute_name=name, attribute_type=kind)
        return n.outputs[out]

    def noise(self, vec, scale, detail=4.0, rough=.55, **kw):
        return self('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough}, **kw)

    def finish(self):
        rank = {}

        def walk(n, r):
            if rank.get(n, -1) >= r:
                return
            rank[n] = r
            for s in n.inputs:
                for link in s.links:
                    walk(link.from_node, r + 1)
        for n in self.t.nodes:
            if not any(s.links for s in n.outputs):
                walk(n, 0)
        for r in set(rank.values()):
            for i, n in enumerate(k for k in rank if rank[k] == r):
                n.location = (-260 * r, -320 * i)


def material(name, preview):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*preview, 1)
    m.use_nodes = True
    return m, Tree(m.node_tree)


def drive(socket, expression):
    socket.driver_add('default_value').driver.expression = expression


# ---------------------------------------------------------------- noise in numpy
def value_noise(p, seed):
    """Smooth 3D value noise at points p, about -1..1."""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def h(o):
        q = i + o
        n = (q[..., 0] * 73856093) ^ (q[..., 1] * 19349663) ^ (q[..., 2] * 83492791) ^ (seed * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1
    r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                r = r + w * h(np.array([a, b, c]))
    return r


def fbm(p, seed, octaves=4):
    return sum(value_noise(np.asarray(p) * 2 ** k, seed + k) * .5 ** k for k in range(octaves)) / 1.6


def crack_field(p, seed):
    """Distance to the nearest gap between blocks of charcoal, 0 in the gap."""
    from mathutils import kdtree
    r = np.random.default_rng(seed)
    lo, hi = p.min(0) - 1, p.max(0) + 1
    n = int(np.prod(hi - lo) * 1.0) + 8
    sites = r.uniform(lo, hi, (n, 3))
    out = np.empty(len(p))
    for a in range(0, len(p), 4000):
        d = np.linalg.norm(p[a:a + 4000, None] - sites[None], axis=2)
        d.partition(1, axis=1)
        out[a:a + 4000] = d[:, 1] - d[:, 0]
    return out


# ---------------------------------------------------------------- wood
def burnt(w):
    rad = np.hypot(w[..., 0], w[..., 1])
    heat = np.clip(1.28 - (rad / .80) ** 2.4, 0, 1) * np.clip(1.45 - w[..., 2] / .95, .25, 1)
    return np.clip(heat + .20 * fbm(w * 7, 5, 3), 0, 1)


def wood_material():
    m, t = material('Burning driftwood', (.10, .07, .05))
    burn, crack, grain, end = t.attr('burn'), t.attr('crack'), t.attr('grain'), t.attr('end')
    local = t.attr('local', out='Vector')
    fibre = t.noise(t('ShaderNodeVectorMath', {0: local, 1: (1, 1, .06)}, operation='MULTIPLY'), 190.0, 5.0, .65)
    blotch = t.noise(local, 16.0, 4.0)
    raw = t.mix(t.map(fibre, .34, .68), (.055, .034, .021), (.27, .19, .125))
    raw = t.mix(t.map(blotch, .42, .70), raw, (.30, .265, .22))
    raw = t.mix(t.math('MULTIPLY', end, .8), raw, (.34, .22, .12))
    scorch = t.mix(t.map(burn, .06, .34), raw, (.030, .017, .010))
    char = t.mix(t.map(burn, .20, .44), scorch, (.0048, .0042, .0042))
    up = t('ShaderNodeSeparateXYZ', {0: t('ShaderNodeNewGeometry', None, None).outputs['Normal']}, 2)
    flakes = t.noise(local, 62.0, 5.0, .7)
    # White ash settles on upward faces and along the edges of the charcoal blocks.
    ash = t.math('MULTIPLY', t.map(burn, .45, .85), t.map(t.math('ADD', flakes, t.math('MULTIPLY', up, .16)), .56, .74))
    colour = t.mix(t.math('MULTIPLY', ash, .55), char, (.40, .375, .35))
    bump = t('ShaderNodeBump', {'Height': t.math('ADD', fibre, t.math('MULTIPLY', flakes, .5)), 'Strength': .55, 'Distance': .0035})
    # Seams glow where air reaches the heart of the wood, and breathe on a loop.
    turn = t('ShaderNodeCombineXYZ', None, None)
    drive(turn.inputs[0], f'0.55*cos(2*pi*(frame-1)/{LOOP}*3)')
    drive(turn.inputs[1], f'0.55*sin(2*pi*(frame-1)/{LOOP}*3)')
    breath = t.noise(t('ShaderNodeVectorMath', {0: t('ShaderNodeVectorMath', {0: local, 'Scale': 7.0}, operation='SCALE'), 1: turn.outputs[0]}), 1.0, 2.0)
    seam = t.math('POWER', t.map(crack, .15, .0), 1.8)
    core = t.math('MULTIPLY', t.map(burn, .58, 1.0), t.map(breath, .40, .72, .03, 1.0))
    skin = t.math('MULTIPLY', t.map(burn, .72, 1.0), t.map(t.math('ADD', flakes, t.math('MULTIPLY', breath, .5)), .66, .98))
    live = t.math('MULTIPLY', t.math('ADD', t.math('MULTIPLY', seam, core), t.math('MULTIPLY', skin, .10)), t.math('SUBTRACT', 1.0, t.math('MULTIPLY', ash, .7)))
    ember = t('ShaderNodeBlackbody', {0: t.map(live, 0, .9, 1250, 2150)})
    bs = t('ShaderNodeBsdfPrincipled', {'Base Color': colour, 'Roughness': t.map(burn, .2, .6, .78, .60), 'Normal': bump, 'Specular IOR Level': .35,
                                        'Emission Color': ember, 'Emission Strength': t.math('MULTIPLY', live, 3.0)})
    t('ShaderNodeOutputMaterial', {'Surface': bs}, None)
    t.finish()
    m.cycles.emission_sampling = 'NONE'
    return m


wood_mat = wood_material()
pile = json.load(open(root / 'maps' / 'pile.json'))
mover = max((s for s in pile if s['kind'] == 'drift' and s['reach'] < 1.35 and s['length'] > 1.0), key=lambda s: s['high'])
for s in pile:
    if s['reach'] > 2.3:
        continue
    fine = s['length'] > .8
    nu, nphi = int(s['length'] / .0048), 168 if fine else 90
    P, U, A = shell(s, nu, nphi)
    c = centre(s, np.linspace(0, 1, nu))[:, None]
    out = P - c
    R = np.linalg.norm(out[..., :2], axis=2)
    out = out / np.maximum(R, 1e-6)[..., None]
    m = np.array(s['matrix'])
    world = P @ m[:3, :3].T + m[:3, 3]
    burn = burnt(world)
    q = np.stack([P[..., 0] / .021, P[..., 1] / .021, P[..., 2] / .036], -1).reshape(-1, 3) + .35 * np.stack([fbm(P.reshape(-1, 3) * 40, s['seed'] % 997 + k, 2) for k in range(3)], -1)
    crack = crack_field(q, s['seed']).reshape(R.shape)
    gap = np.exp(-(crack / .13) ** 2)
    long = np.stack([P[..., 0] * 95, P[..., 1] * 95, P[..., 2] * 7], -1)
    grain = fbm(long, s['seed'] % 991, 3)
    split = np.exp(-(value_noise(np.stack([np.cos(A) * 3.1, np.sin(A) * 3.1, P[..., 2] * 2.2], -1), s['seed'] % 983) / .05) ** 2)
    charred = np.clip((burn - .3) / .3, 0, 1)
    lift = grain * .0030 * (1 - .4 * charred) - split * .0055 - gap * charred * .0075 + fbm(P * 26, s['seed'] % 977, 3) * .0035
    lift -= charred * .10 * R * np.clip(fbm(world * 5, 3, 2) + .4, 0, 1)
    end = np.minimum(U, 1 - U) * s['length']
    lift -= .010 * np.exp(-(end / .012) ** 2)
    P = P + out * (lift * np.clip(R / .03, .3, 1))[..., None]
    # Close both ends with rings so the sawn or broken face has its own detail.
    rings = 9
    caps = []
    for tip, sign in ((0, -1), (-1, 1)):
        for k in range(1, rings + 1):
            f = 1 - k / rings
            ring = c[tip] + (P[tip] - c[tip]) * f
            rough = .010 * value_noise(np.stack([ring[:, 0] * 60, ring[:, 1] * 60, np.full(nphi, 3. + sign)], -1), s['seed'] % 971) * (k < rings)
            ring = ring + [0, 0, 1] * (sign * .004 * (1 - f) + rough)[:, None]
            caps.append((tip, ring))
    V = np.concatenate([P.reshape(-1, 3)] + [r for _, r in caps])
    n0 = nu * nphi
    i, k = np.meshgrid(np.arange(nu - 1), np.arange(nphi), indexing='ij')
    a, b = (i * nphi + k).ravel(), (i * nphi + (k + 1) % nphi).ravel()
    faces = [np.stack([a, b, b + nphi, a + nphi], 1)]
    k = np.arange(nphi)
    for side in (0, 1):
        prev = k if side == 0 else (nu - 1) * nphi + k
        for j in range(rings):
            cur = n0 + (side * rings + j) * nphi + k
            quad = np.stack([prev, np.roll(prev, -1), np.roll(cur, -1), cur], 1)
            faces.append(quad[:, ::-1] if side == 0 else quad)
            prev = cur
    capw = np.concatenate([r for _, r in caps]) @ m[:3, :3].T + m[:3, 3]
    me = mesh(f"Wood {s['id']:02d}", V, np.concatenate(faces), wood_mat)
    capn = len(V) - n0
    attribute(me, 'burn', np.r_[burn.ravel(), burnt(capw)].astype(np.float32))
    attribute(me, 'crack', np.r_[crack.ravel(), np.full(capn, .3)].astype(np.float32))
    attribute(me, 'grain', np.r_[grain.ravel(), np.zeros(capn)].astype(np.float32))
    attribute(me, 'end', np.r_[np.zeros(n0), np.ones(capn)].astype(np.float32))
    attribute(me, 'local', (V + s['id'] * 1.7).astype(np.float32), 'FLOAT_VECTOR')
    o = add(f"Wood {s['id']:02d}", me, WOOD)
    o.matrix_world = Matrix(m.tolist())
    if s is mover:
        # It slips as the wood under it gives way, then creeps back unseen before the loop closes.
        base = o.location.copy()
        for f in range(1, LOOP + 2):
            j = f - 1 - SHIFT
            drop = 0 if j < 0 else (1 - np.exp(-j / 2.2) * np.cos(j * .75)) * (1 - np.clip((j - 14) / 122, 0, 1) ** 2 * (3 - 2 * np.clip((j - 14) / 122, 0, 1)))
            o.location = base + Vector((.012, -.004, -.026)) * float(drop)
            o.keyframe_insert('location', frame=f)
print('wood done, moving piece', mover['id'], flush=True)


# ---------------------------------------------------------------- shore
WATER = -.052


def ground(x, y):
    p = np.stack([x, y, np.zeros_like(x)], -1)
    slope = np.clip((-y - 1.45) / 1.5, 0, 1)
    z = -.085 * slope ** 1.2 * (3 - 2 * slope) / 1
    z = z + .030 * fbm(p * .9, 41, 3) + .011 * fbm(p * 4.5, 47, 3) * (1 - .5 * slope) + .0032 * fbm(p * 24, 53, 3)
    rad = np.hypot(x, y)
    z = z * np.clip((rad - .25) / 1.0, .12, 1) + .016 * np.exp(-(rad / .85) ** 4)
    return z


def shore_material():
    m, t = material('Damp sand and ash', (.12, .09, .065))
    geo = t('ShaderNodeNewGeometry', None, None).outputs['Position']
    x, y, z = (t('ShaderNodeSeparateXYZ', {0: geo}, i) for i in range(3))
    rad = t('ShaderNodeVectorMath', {0: t('ShaderNodeVectorMath', {0: geo, 1: (1, 1, 0)}, operation='MULTIPLY')}, None, operation='LENGTH').outputs['Value']
    fine, coarse = t.noise(geo, 420.0, 3.0, .7), t.noise(geo, 5.5, 5.0)
    colour = t.mix(t.map(fine, .30, .72), (.060, .044, .030), (.255, .195, .135))
    colour = t.mix(t.map(coarse, .40, .68), colour, t('ShaderNodeVectorMath', {0: colour, 1: (.62, .60, .60)}, operation='MULTIPLY'))
    # Height above the water decides how wet the sand is.
    wet = t.map(t.math('ADD', z, t.math('MULTIPLY', coarse, -.012)), .004, -.040)
    colour = t.mix(t.math('MULTIPLY', wet, .80), colour, (.022, .016, .012))
    soot = t.math('MULTIPLY', t.map(t.math('ADD', rad, t.math('MULTIPLY', coarse, .7)), 1.75, 1.15), t.map(t.noise(geo, 34.0, 4.0), .34, .58, .35, 1.0))
    colour = t.mix(t.math('MULTIPLY', soot, .88), colour, (.014, .0125, .012))
    ash = t.math('MULTIPLY', t.map(rad, 1.05, .45), t.map(t.noise(geo, 21.0, 6.0, .7), .46, .66))
    colour = t.mix(t.math('MULTIPLY', ash, .7), colour, (.34, .32, .30))
    grains = t('ShaderNodeBump', {'Height': t.math('ADD', fine, t.noise(geo, 120.0, 2.0)), 'Strength': t.map(wet, 0, 1, .50, .10), 'Distance': .0022})
    coals = t.math('MULTIPLY', t.map(rad, .74, .30), t.map(t.noise(geo, 48.0, 4.0, .7), .54, .72))
    bs = t('ShaderNodeBsdfPrincipled', {'Base Color': colour, 'Roughness': t.map(wet, 0, 1, .88, .16), 'Normal': grains, 'IOR': 1.36,
                                        'Emission Color': (1, .27, .022, 1), 'Emission Strength': t.math('MULTIPLY', coals, 1.6)})
    t('ShaderNodeOutputMaterial', {'Surface': bs}, None)
    t.finish()
    m.cycles.emission_sampling = 'NONE'
    return m


# Dense where the camera sees detail, stretching out into the dark behind.
gx = np.concatenate([-np.geomspace(4.2, 30, 60)[::-1], np.linspace(-4.2, 4.2, 900)[1:-1], np.geomspace(4.2, 30, 60)])
gy = np.concatenate([np.linspace(-7.6, 2.2, 1000)[:-1], np.geomspace(2.2 + 8, 48, 90) - 8])
X, Y = np.meshgrid(gx, gy)
Z = ground(X, Y)
i, k = np.meshgrid(np.arange(len(gy) - 1), np.arange(len(gx) - 1), indexing='ij')
a = (i * len(gx) + k).ravel()
add('Shore', mesh('Shore', np.stack([X, Y, Z], -1).reshape(-1, 3), np.stack([a, a + 1, a + len(gx) + 1, a + len(gx)], 1), shore_material()), SHORE)

m, t = material('Still water', (.02, .05, .07))
geo = t('ShaderNodeNewGeometry', None, None).outputs['Position']
turn = t('ShaderNodeCombineXYZ', None, None)
for a, fn in ((0, 'cos'), (1, 'sin')):
    drive(turn.inputs[a], f'0.09*{fn}(2*pi*(frame-1)/{LOOP}*2)')
slow = t.noise(t('ShaderNodeVectorMath', {0: t('ShaderNodeVectorMath', {0: geo, 1: (1.0, 2.6, 1)}, operation='MULTIPLY'), 1: turn.outputs[0]}), 2.4, 2.0, .5)
quick = t.noise(t('ShaderNodeVectorMath', {0: t('ShaderNodeVectorMath', {0: geo, 1: (1.0, 2.2, 1)}, operation='MULTIPLY'), 1: turn.outputs[0]}, operation='SUBTRACT'), 11.0, 2.0, .5)
ripple = t('ShaderNodeBump', {'Height': t.math('ADD', slow, t.math('MULTIPLY', quick, .16)), 'Strength': .32, 'Distance': .020})
fres = t('ShaderNodeFresnel', {'IOR': 1.333, 'Normal': ripple})
surf = t('ShaderNodeMixShader', {0: fres, 1: t('ShaderNodeBsdfTransparent', {'Color': (.62, .66, .64, 1)}), 2: t('ShaderNodeBsdfGlossy', {'Roughness': .035, 'Normal': ripple})})
t('ShaderNodeOutputMaterial', {'Surface': surf}, None)
t.finish()
water = add('Water', mesh('Water', [(-30, -7.6, WATER), (30, -7.6, WATER), (30, -1.2, WATER), (-30, -1.2, WATER)], [(0, 1, 2, 3)], m), SHORE)
water.visible_shadow = False


def stone_material():
    m, t = material('Shore stones', (.2, .19, .18))
    tone = t.attr('tone', 'INSTANCER')
    pos = t('ShaderNodeTexCoord', None, None).outputs['Object']
    z = t('ShaderNodeSeparateXYZ', {0: t('ShaderNodeNewGeometry', None, None).outputs['Position']}, 2)
    c = t('ShaderNodeValToRGB', {0: tone}, None)
    e = c.color_ramp.elements
    e[0].color, e[1].color = (.045, .043, .045, 1), (.36, .33, .29, 1)
    for p, col in ((.35, (.13, .10, .085, 1)), (.6, (.20, .19, .185, 1)), (.8, (.24, .15, .10, 1))):
        e.new(p).color = col
    speck = t.noise(pos, 7.0, 6.0, .7)
    colour = t.mix(t.map(speck, .40, .66, 0, .7), c.outputs[0], (.035, .033, .032))
    damp = t.map(z, .015, -.035)
    colour = t.mix(t.math('MULTIPLY', damp, .6), colour, (.012, .011, .011))
    bump = t('ShaderNodeBump', {'Height': speck, 'Strength': .3, 'Distance': .03})
    t('ShaderNodeOutputMaterial', {'Surface': t('ShaderNodeBsdfPrincipled', {'Base Color': colour, 'Roughness': t.map(damp, 0, 1, .66, .10), 'Normal': bump})}, None)
    t.finish()
    return m


def geometry_group(name):
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'):
        g.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    t = Tree(g)
    return g, t, t('NodeGroupInput')


def named(t, name, kind='FLOAT'):
    return t('GeometryNodeInputNamedAttribute', {'Name': name}, data_type=kind)


def scatter(name, pts, turn, size, tone, shapes, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(pts).tolist(), [], [])
    attribute(me, 'turn', np.asarray(turn, np.float32), 'FLOAT_VECTOR')
    attribute(me, 'size', np.asarray(size, np.float32), 'FLOAT_VECTOR')
    attribute(me, 'tone', np.asarray(tone, np.float32))
    attribute(me, 'shape', rng.integers(0, len(shapes.objects), len(pts)).astype(np.int32), 'INT')
    o = add(name, me, coll)
    g, t, geo = geometry_group(name)
    src = t('GeometryNodeCollectionInfo', {'Collection': shapes, 'Separate Children': True, 'Reset Children': True})
    inst = t('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': src, 'Pick Instance': True, 'Instance Index': named(t, 'shape', 'INT'),
                                              'Scale': named(t, 'size', 'FLOAT_VECTOR'), 'Rotation': t('FunctionNodeEulerToRotation', {0: named(t, 'turn', 'FLOAT_VECTOR')})})
    t('NodeGroupOutput', {0: inst}, None)
    t.finish()
    o.modifiers.new(name, 'NODES').node_group = g
    return o


def icosphere(level):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=level, radius=1)
    o = bpy.context.object
    me = o.data
    bpy.data.objects.remove(o)
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    f = np.array([p.vertices[:] for p in me.polygons])
    bpy.data.meshes.remove(me)
    return v.reshape(-1, 3), f


v0, f0 = icosphere(4)
stone_mat = stone_material()
stones, coals = bpy.data.collections.new('Stone shapes'), bpy.data.collections.new('Charcoal shapes')
for k in range(12):
    v = v0 * (1 + .20 * value_noise(v0 * 1.1 + 9 * k, 60 + k)[:, None] + .07 * value_noise(v0 * 2.7, 90 + k)[:, None]) * [1, rng.uniform(.65, .95), rng.uniform(.38, .62)]
    stones.objects.link(bpy.data.objects.new(f'Stone {k:02d}', mesh(f'Stone {k:02d}', v, f0, stone_mat)))
m, t = material('Charcoal crumbs', (.02, .02, .02))
hot = t.attr('tone', 'INSTANCER')
t('ShaderNodeOutputMaterial', {'Surface': t('ShaderNodeBsdfPrincipled', {'Base Color': (.012, .011, .011, 1), 'Roughness': .55, 'Emission Color': (1, .27, .02, 1),
                                                                        'Emission Strength': t.map(hot, .80, 1.0, 0, 2.2)})}, None)
t.finish()
m.cycles.emission_sampling = 'NONE'
for k in range(8):
    v = np.clip(v0 * 1.5, -1 + .25 * rng.random(3), 1 - .25 * rng.random(3)) * [1, rng.uniform(.5, .9), rng.uniform(.4, .8)]
    v = v + .10 * value_noise(v * 3, 200 + k)[:, None] * v0
    coals.objects.link(bpy.data.objects.new(f'Charcoal {k:02d}', mesh(f'Charcoal {k:02d}', v, f0, m)))

# Stones gather in a drift along the waterline and thin out up the beach.
n = 26000
px, py = rng.uniform(-5.2, 5.2, n), rng.uniform(-6.6, 4.5, n)
band = .16 + .84 * np.exp(-((py + 2.0 + .22 * np.sin(px * 1.3)) / .55) ** 2) + .25 * (py < -2.6)
clump = np.clip(.55 + .9 * fbm(np.stack([px, py, 0 * px], -1) * 1.1, 71, 3), .05, 1.4)
keep = (rng.random(n) < band * clump * .75) & (np.hypot(px, py) > 1.02)
px, py = px[keep], py[keep]
r = np.minimum(.0062 * (1 - rng.random(len(px))) ** -.55, .070) * np.where(np.hypot(px, py + 6.6) < 1.2, .6, 1)
pz = ground(px, py) + r * .16
scatter('Shore stones', np.stack([px, py, pz], 1), np.stack([rng.normal(0, .22, len(px)), rng.normal(0, .22, len(px)), rng.uniform(0, 6.28, len(px))], 1),
        np.stack([r * rng.uniform(.8, 1.25, len(px)) for _ in range(3)], 1), rng.random(len(px)), stones, SHORE)
n = 2600
a, d = rng.uniform(0, 2 * pi, n), np.abs(rng.normal(0, .62, n)) + .12
px, py = np.cos(a) * d, np.sin(a) * d
r = np.minimum(.0048 * (1 - rng.random(n)) ** -.6, .040)
scatter('Charcoal crumbs', np.stack([px, py, ground(px, py) + r * .3], 1), rng.uniform(0, 6.28, (n, 3)), np.repeat(r[:, None], 3, 1),
        np.clip(1.15 - d / 1.1, 0, 1) * rng.uniform(.6, 1.08, n), coals, SHORE)
print('shore done', flush=True)

# ---------------------------------------------------------------- flames
vol = bpy.data.volumes.new('Flames')
vol.filepath = str(VDB / 'fire_0001.vdb')
vol.is_sequence, vol.frame_start, vol.frame_duration, vol.frame_offset, vol.sequence_mode = True, 1, LOOP, 0, 'REPEAT'
flames = add('Flames', vol, FIRE)
m, t = material('Glowing soot', (1, .45, .08))
glow, heat = t.attr('flame'), t.attr('heat')
# Set a little hotter than real soot: the film curve turns pure blackbody orange pink as it brightens.
kelvin = t.map(heat, .26, .92, 1420, 2850, smooth=False)
bright = t.math('POWER', t.map(heat, .22, .92, .10, 1.0, smooth=False), 3.4)
em = t('ShaderNodeEmission', {'Color': t('ShaderNodeBlackbody', {0: kelvin}), 'Strength': t.math('MULTIPLY', t.math('MULTIPLY', glow, bright), 19.0)})
ab = t('ShaderNodeVolumeAbsorption', {'Color': (.55, .30, .12, 1), 'Density': t.math('MULTIPLY', glow, 1.5)})
t('ShaderNodeOutputMaterial', {'Volume': t('ShaderNodeAddShader', {0: em, 1: ab})}, None)
t.finish()
vol.materials.append(m)
# Lamps driven by the simulation light the scene; the flames themselves are seen and reflected.
flames.visible_diffuse = flames.visible_shadow = False

d = np.load(root / 'maps' / f'light_{MODE}.npz')
cells, blend, block, dx, size = d['cells'], int(d['blend']), int(d['block']), float(d['dx']), d['size']
body = cells[blend:blend + LOOP].astype(np.float64)
head = cells[:blend].astype(np.float64)
for k in range(blend):
    w = (k + 1) / (blend + 1)
    w = w * w * (3 - 2 * w)
    j = LOOP - blend + k
    e = body[j, ..., 3] * (1 - w) + head[k, ..., 3] * w
    p = body[j, ..., :3] * (body[j, ..., 3:] * (1 - w)) + head[k, ..., :3] * (head[k, ..., 3:] * w)
    body[j] = np.concatenate([p / np.maximum(e, 1e-9)[..., None], e[..., None]], -1)
G = 4
T, cz, cy, cx, _ = body.shape
gz, gy_, gx_ = (np.arange(n) // G for n in (cz, cy, cx))
label = (gz[:, None, None] * 100 + gy_[None, :, None] * 10 + gx_[None, None, :])
names, inv = np.unique(label, return_inverse=True)
inv = inv.reshape(label.shape)
E = np.stack([np.bincount(inv.ravel(), body[f, ..., 3].ravel(), len(names)) for f in range(T)])
C = np.stack([[np.bincount(inv.ravel(), (body[f, ..., 3] * body[f, ..., a]).ravel(), len(names)) for a in range(3)] for f in range(T)])
C = C.transpose(0, 2, 1) / np.maximum(E, 1e-9)[..., None]
top = np.argsort(-E.mean(0))[:30]
lift = E.sum(1).mean() / E[:, top].sum(1).mean()
unit = 1150. * lift / E.sum(1).mean()
total = E.sum(1) / E.sum(1).mean()
np.save(root / 'maps' / 'brightness.npy', total)
wrap = lambda x, n: sum(np.roll(x, k, 0) for k in range(-n, n + 1)) / (2 * n + 1)
for r_, g_ in enumerate(top):
    power, spot = E[:, g_] * unit, C[:, g_]
    mean = (spot * E[:, g_, None]).sum(0) / E[:, g_].sum()
    spot = wrap(np.where(E[:, g_, None] > .05 * E[:, g_].mean(), spot, mean), 1)
    xyz = (spot + .5) * dx - [size[0] * dx / 2, size[1] * dx / 2, 0]
    xyz[:, 2] = np.maximum(xyz[:, 2], .07)
    lamp = bpy.data.lights.new(f'Flame light {r_:02d}', 'POINT')
    hgt = xyz[:, 2].mean()
    lamp.color, lamp.shadow_soft_size = (1.0, .43 - .05 * min(1, hgt / 2), .125 - .035 * min(1, hgt / 2)), .10
    o = add(f'Flame light {r_:02d}', lamp, LIGHT)
    o.visible_camera = o.visible_glossy = False
    for f in range(T + 1):
        lamp.energy = float(power[f % T])
        lamp.keyframe_insert('energy', frame=f + 1)
        o.location = xyz[f % T]
        o.keyframe_insert('location', frame=f + 1)
print('lamps', len(top), 'brightness range over loop', total.min().round(2), total.max().round(2), flush=True)

# ---------------------------------------------------------------- sparks
d = np.load(root / 'maps' / f'sparks_{MODE}.npz')
pos, vel, birth, life, count = d['pos'], d['vel'], d['birth'], d['life'], int(d['count'])
P_, V_, F_, G_, I_ = [], [], [], [], []
for f in range(LOOP):
    age = (f - birth[:count]) % LOOP
    j = np.where(f >= birth[:count], f, f + LOOP)
    ok = (age < life[:count]) & (j < len(pos)) & (age > .5)
    i = np.where(ok)[0]
    p = pos[j[i], i]
    i, p = i[p[:, 3] > 0], p[p[:, 3] > 0]
    fade = 1 - age[i] / life[i]
    P_.append(p[:, :3]); V_.append(vel[(f + LOOP * (f < birth[i])), i]); F_.append(np.full(len(i), f)); G_.append(fade); I_.append(i)
P_, V_, F_, G_, I_ = (np.concatenate(a) for a in (P_, V_, F_, G_, I_))
kind = np.random.default_rng(8).random(count)
me = bpy.data.meshes.new('Sparks')
me.from_pydata(P_.tolist(), [], [])
attribute(me, 'f', F_.astype(np.int32), 'INT')
attribute(me, 'velocity_', V_.astype(np.float32), 'FLOAT_VECTOR')
attribute(me, 'glow', G_.astype(np.float32))
# Most flecks are hair-thin; a few are proper embers. They shrink as they burn away.
attribute(me, 'girth', ((.00075 + .0024 * kind[I_] ** 3.5) * (.55 + .45 * G_)).astype(np.float32))
m, t = material('Spark', (1, .5, .1))
g_ = t.attr('glow', 'INSTANCER')
t('ShaderNodeOutputMaterial', {'Surface': t('ShaderNodeEmission', {'Color': t('ShaderNodeBlackbody', {0: t.map(g_, 0, .85, 1300, 2600, smooth=False)}),
                                                                 'Strength': t.math('ADD', t.math('MULTIPLY', t.math('POWER', g_, 1.4), 58.0), 4.0)})}, None)
t.finish()
m.cycles.emission_sampling = 'NONE'
sparks = add('Sparks', me, FIRE)
g, t, geo = geometry_group('Sparks in the air')
now = t.math('FLOORED_MODULO', t.math('SUBTRACT', t.math('ROUND', t('GeometryNodeInputSceneTime', None, None).outputs['Frame']), 1.0), float(LOOP))
other = t.math('GREATER_THAN', t.math('ABSOLUTE', t.math('SUBTRACT', named(t, 'f', 'INT'), now)), .5)
pts = t('GeometryNodeMeshToPoints', {0: t('GeometryNodeDeleteGeometry', {0: geo, 'Selection': other})})
v = named(t, 'velocity_', 'FLOAT_VECTOR')
speed = t('ShaderNodeVectorMath', {0: v}, None, operation='LENGTH').outputs['Value']
girth = named(t, 'girth')
# Each fleck is drawn as the streak it leaves while the shutter is open.
length = t.math('ADD', girth, t.math('MULTIPLY', speed, .5 / 30 / 2))
ball = t('GeometryNodeSetMaterial', {'Geometry': t('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}), 'Material': m})
inst = t('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': ball, 'Scale': t('ShaderNodeCombineXYZ', {0: girth, 1: girth, 2: length}),
                                          'Rotation': t('FunctionNodeAlignRotationToVector', {'Vector': v}, axis='Z')})
t('NodeGroupOutput', {0: inst}, None)
t.finish()
sparks.modifiers.new('Sparks', 'NODES').node_group = g
sparks.visible_diffuse = sparks.visible_shadow = False
print('sparks per frame', np.bincount(F_, minlength=LOOP).min(), 'to', np.bincount(F_, minlength=LOOP).max(), flush=True)

# ---------------------------------------------------------------- smoke: two drifting layers that trade places so the loop closes
m, t = material('Lit smoke', (.3, .2, .15))
geo = t('ShaderNodeNewGeometry', None, None).outputs['Position']
layers = []
for k in (0, 1):
    off = t('ShaderNodeCombineXYZ', {0: 7.3 * k, 1: 3.1 * k}, None)
    drive(off.inputs[2], f'-1.55*(((frame-1)/{LOOP}+{k}*0.5)%1)*{LOOP}/30')
    share = t('ShaderNodeValue', None, None)
    drive(share.outputs[0], f'0.5-0.5*cos(2*pi*((frame-1)/{LOOP}+{k}*0.5))')
    p = t('ShaderNodeVectorMath', {0: t('ShaderNodeVectorMath', {0: geo, 1: off.outputs[0]}), 1: (1.5, 1.5, .85)}, operation='MULTIPLY')
    puff = t.map(t('ShaderNodeTexNoise', {'Vector': p, 'Scale': 1.0, 'Detail': 4.0, 'Roughness': .6, 'Distortion': .7}), .46, .74)
    layers.append(t.math('MULTIPLY', puff, share.outputs[0]))
x, y, z = (t('ShaderNodeSeparateXYZ', {0: geo}, i) for i in range(3))
wide = t.math('ADD', .24, t.math('MULTIPLY', z, .16))
rad = t('ShaderNodeVectorMath', {0: t('ShaderNodeCombineXYZ', {0: t.math('SUBTRACT', x, t.math('MULTIPLY', z, .06)), 1: y})}, None, operation='LENGTH').outputs['Value']
column = t.math('MULTIPLY', t.map(t.math('DIVIDE', rad, wide), 1.25, .1), t.math('MULTIPLY', t.map(z, 1.5, 2.5), t.map(z, 4.6, 2.7)))
s_ = t.math('MULTIPLY', t.math('MULTIPLY', t.math('ADD', *layers), column), .085)
t('ShaderNodeOutputMaterial', {'Volume': t('ShaderNodeEmission', {'Color': (1, .40, .16, 1), 'Strength': s_})}, None)
t.finish()
box = [(a, b, c) for a in (-1.4, 1.6) for b in (-1.2, 1.2) for c in (1.4, 4.7)]
smoke = add('Smoke', mesh('Smoke', box, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m), FIRE)
smoke.visible_diffuse = smoke.visible_shadow = False
smoke.display_type = 'WIRE'

# ---------------------------------------------------------------- night
w = sc.world = bpy.data.worlds.new('Night')
w.use_nodes = True
t = Tree(w.node_tree)
z = t('ShaderNodeSeparateXYZ', {0: t('ShaderNodeTexCoord', None, None).outputs['Generated']}, 2)
sky = t('ShaderNodeValToRGB', {0: t.map(z, -.02, .55, smooth=False)}, None)
e = sky.color_ramp.elements
# A faint band of dusk sits above the far shore, which itself melts into the dark.
e[0].color, e[1].color = (.0004, .0006, .0011, 1), (.0007, .0012, .0032, 1)
e.new(.16).color = (.0020, .0032, .0066, 1)
t('ShaderNodeOutputWorld', {'Surface': t('ShaderNodeBackground', {'Color': sky.outputs[0], 'Strength': 1.0})}, None)
t.finish()

cam = bpy.data.cameras.new('Shoreline camera')
c = sc.camera = add('Shoreline camera', cam, LIGHT)
c.location, c.rotation_euler = (-.52, -7.35, .58), (pi / 2, 0, 0)
cam.lens, cam.sensor_width = 41, 36
cam.shift_y = .092
cam.clip_end = 200
cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop, cam.dof.aperture_blades = True, 6.9, 1.7, 9

# ---------------------------------------------------------------- render
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
r.fps, sc.frame_start, sc.frame_end = 30, 1, LOOP
r.use_persistent_data, r.use_motion_blur = True, False      # flames and sparks already carry their own shutter smear
r.image_settings.file_format, r.image_settings.color_depth, r.image_settings.compression = 'PNG', '16', 15
r.filepath = '//frames/ember_shore_####'
cy = sc.cycles
cy.samples, cy.adaptive_threshold, cy.adaptive_min_samples = 192, .012, 48
cy.use_denoising, cy.denoiser, cy.denoising_prefilter = True, 'OPENIMAGEDENOISE', 'ACCURATE'
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 6, 3, 3, 2, 8
cy.volume_bounces, cy.volume_biased, cy.volume_step_rate = 0, True, 1.0
cy.sample_clamp_indirect, cy.blur_glossy = 8, .3
cy.caustics_reflective = cy.caustics_refractive = False
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = 'AgX', 'AgX - Medium High Contrast', 0.0

g = sc.compositing_node_group = bpy.data.node_groups.new('Lens and grade', 'CompositorNodeTree')
g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
t = Tree(g)
img = t('CompositorNodeRLayers', None, None).outputs['Image']
img = t('CompositorNodeGlare', {'Image': img, 'Type': 'Bloom', 'Quality': 'High', 'Threshold': 2.0, 'Strength': .20, 'Size': .62})
t('NodeGroupOutput', {0: img}, None)
t.finish()

sc.frame_set(110)
bpy.context.window.workspace.name = 'Ember Shore'
for a in bpy.context.screen.areas:
    if a.type == 'VIEW_3D':
        sp = a.spaces.active
        sp.overlay.show_overlays = False
        sp.shading.color_type, sp.shading.background_type = 'MATERIAL', 'VIEWPORT'
        sp.shading.background_color = (.006, .008, .015)
        sp.region_3d.view_perspective = 'CAMERA'
print('scene', sc.statistics(bpy.context.view_layer), flush=True)
dest = root / sys.argv[-1]
assert dest.parent == root and dest.suffix == '.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
