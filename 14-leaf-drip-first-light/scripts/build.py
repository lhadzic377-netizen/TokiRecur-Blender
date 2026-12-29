"""Builds First Light. blender -b --factory-startup --python build.py -- First_Light.blend

One Blender unit is 1 cm; the maths modules work in millimetres.
"""
import sys
from math import pi, radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from leafgeo import ANCHOR, N, Q_MAX, S_MAX, frame, half_width, surface, swing  # noqa: E402

assert bpy.app.background and not bpy.data.filepath
MM = 0.1
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = 'First Light'
rng = np.random.default_rng(77)


# ---------------------------------------------------------------- helpers
def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or sc.collection).children.link(c)
    return c


LEAF, WATER, BACK, LIGHT = (collection(n) for n in ('Leaf', 'Water', 'Background', 'Light'))


def add(name, data, coll, parent=None):
    o = bpy.data.objects.new(name, data)
    coll.objects.link(o)
    o.parent = parent
    return o


def mesh(name, verts, faces, mat=None, uv=None, smooth=True):
    verts, faces = np.asarray(verts, np.float32), np.asarray(faces, np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    me.update(calc_edges=True)
    if uv is not None:
        me.uv_layers.new(name='UV').data.foreach_set('uv', np.asarray(uv, np.float32)[faces.ravel()].ravel())
    if mat:
        me.materials.append(mat)
    me.polygons.foreach_set('use_smooth', np.full(len(faces), smooth))
    return me


class Tree:
    def __init__(self, t):
        self.t = t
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

    def scale(self, colour, k):
        return self('ShaderNodeVectorMath', {0: colour, 'Scale': k}, operation='SCALE')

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
                n.location = (-260 * r, -330 * i)


def material(name, preview):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*preview, 1)
    m.use_nodes = True
    return m, Tree(m.node_tree)


def image(name, colour=False):
    im = bpy.data.images.load(str(ROOT / 'maps' / name))
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return im


# ---------------------------------------------------------------- materials
def leaf_material(name, hero=True):
    m, t = material(name, (.12, .33, .03))
    tex = lambda f, c=False: t('ShaderNodeTexImage', image=IMAGES[f], extension='EXTEND', interpolation='Cubic')
    base, glow = tex('base'), tex('glow')
    normal = t('ShaderNodeBump', {'Height': tex('micro'), 'Strength': .55, 'Distance': .0032})
    if not hero:
        normal = t('ShaderNodeBump', {'Height': tex('relief'), 'Strength': .5, 'Distance': .06, 'Normal': normal})
        base, glow = (t('ShaderNodeHueSaturation', {'Hue': .5 + h, 'Saturation': .95, 'Value': v, 'Color': c})
                      for h, v, c in ((.012, .7, base), (-.006, .85, glow)))
    skin = t('ShaderNodeBsdfPrincipled', {'Base Color': base, 'Roughness': tex('rough'), 'IOR': 1.42, 'Normal': normal,
                                          'Specular IOR Level': .42, 'Sheen Weight': .06, 'Sheen Roughness': .4})
    through = t('ShaderNodeBsdfTranslucent', {'Color': glow, 'Normal': normal})
    body = t('ShaderNodeMixShader', {0: .52, 1: skin, 2: through})
    if hero:
        # Sky light gathered by each bead, traced in maps.py, lands on the skin below it.
        focus = t('ShaderNodeEmission', {'Color': base, 'Strength': t.math('MULTIPLY', tex('caustic'), 7 * .85)})
        body = t('ShaderNodeAddShader', {0: body, 1: focus})
        m.cycles.emission_sampling = 'NONE'
    t('ShaderNodeOutputMaterial', {'Surface': body}, None)
    t.finish()
    return m


IMAGES = {'base': image('base.png', True), 'glow': image('glow.png', True)}
IMAGES.update({k: image(k + '.png') for k in ('rough', 'micro', 'caustic', 'relief')})
hero_mat, back_mat = leaf_material('Leaf'), leaf_material('Leaf, distant', False)


def water_material():
    m, t = material('Water, n = 1.333', (.65, .85, .95))
    glass = t('ShaderNodeBsdfGlass', {'Color': (.992, .998, 1, 1), 'Roughness': 0.0, 'IOR': 1.333})
    # Clear water casts almost no shadow; its bright and dark pattern on the leaf comes from the caustic map.
    facing = t('ShaderNodeLayerWeight', {'Blend': .35}, 1)
    tint = t('ShaderNodeMixRGB', {0: t.math('POWER', facing, 3.0), 1: (.96, .985, .98, 1), 2: (.45, .50, .48, 1)})
    clear = t('ShaderNodeBsdfTransparent', {'Color': tint})
    path = t('ShaderNodeLightPath', None, None)
    veil = t.math('MAXIMUM', path.outputs['Is Shadow Ray'], path.outputs['Is Diffuse Ray'])
    t('ShaderNodeOutputMaterial', {'Surface': t('ShaderNodeMixShader', {0: veil, 1: glass, 2: clear})}, None)
    t.finish()
    return m


water = water_material()


def simple(name, colour, rough, through=None):
    m, t = material(name, colour)
    s = t('ShaderNodeBsdfPrincipled', {'Base Color': (*colour, 1), 'Roughness': rough})
    if through:
        s = t('ShaderNodeMixShader', {0: .5, 1: s, 2: t('ShaderNodeBsdfTranslucent', {'Color': (*through, 1)})})
    t('ShaderNodeOutputMaterial', {'Surface': s}, None)
    t.finish()
    return m


hair_mat = simple('Leaf hair', (.55, .62, .42), .35, (.80, .88, .55))
twig_mat = simple('Twig', (.055, .035, .018), .7)
mote_mat = simple('Mist speck', (.8, .85, .85), .3, (.9, .92, .85))


# ---------------------------------------------------------------- leaf
def blade(ns, nq, s_top, relief=None):
    """Dense grid with a sharp toothed outline; columns bunch slightly toward the midrib."""
    s = np.linspace(0, s_top, ns)
    u = np.linspace(-1, 1, nq)
    w = np.stack([half_width(s, -1), half_width(s, 1)], 1)
    S = np.repeat(s[:, None], nq, 1)
    Q = np.where(u[None] < 0, w[:, :1], w[:, 1:]) * (np.sign(u) * np.abs(u) ** 1.12)[None]
    r = None
    if relief is not None:
        px = 30
        y, x = np.clip(S * px - .5, 0, relief.shape[0] - 1.001), np.clip((Q + Q_MAX) * px - .5, 0, relief.shape[1] - 1.001)
        i, j = y.astype(int), x.astype(int)
        a, b = y - i, x - j
        r = (relief[i, j] * (1 - a) * (1 - b) + relief[i + 1, j] * a * (1 - b) + relief[i, j + 1] * (1 - a) * b + relief[i + 1, j + 1] * a * b)
        r = r * np.clip(S / 4, .12, 1) * np.clip((1 - np.abs(u)) / .05, 0, 1)[None]
    P = surface(S, Q, r)
    i, j = np.meshgrid(np.arange(ns - 1), np.arange(nq - 1), indexing='ij')
    k = (i * nq + j).ravel()
    faces = np.stack([k, k + 1, k + nq + 1, k + nq], 1)
    uv = np.stack([(Q + Q_MAX) / (2 * Q_MAX), S / S_MAX], -1)
    return P.reshape(-1, 3), faces, uv.reshape(-1, 2)


relief = np.load(ROOT / 'maps' / 'relief.npy')
pivot = add('Stalk, swings with the drop', None, LEAF)
pivot.location = Vector(ANCHOR * MM)
pivot.empty_display_size = .3
P, F, UV = blade(940, 520, 34.0, relief)
leaf = add('Leaf', mesh('Leaf', (P - ANCHOR) * MM, F, hero_mat, UV), LEAF, pivot)
for f in range(-1, N + 2):
    pivot.rotation_euler[1] = float(swing(f))
    pivot.keyframe_insert('rotation_euler', index=1, frame=f + 1)


# ---------------------------------------------------------------- dew
def bead_prototypes(count=10, rings=22, seg=40):
    """Sessile beads: flattened caps with slightly wandering outlines, open where they meet the leaf."""
    coll = bpy.data.collections.new('Dew shapes')
    for c in range(count):
        height = rng.uniform(.62, .98)
        R = (1 + height ** 2) / (2 * height)
        low = np.arccos(np.clip((R - height) / R, -1, 1)) + .16
        th = np.linspace(0, low, rings)
        ph = np.arange(seg) * 2 * pi / seg
        lump = 1 + sum(rng.normal(0, .030 / k) * np.cos(k * ph + rng.uniform(0, 6)) for k in (2, 3, 4))
        rad = R * np.sin(th)[:, None] * (1 + (lump[None] - 1) * np.sin(th / low * pi / 2)[:, None])
        z = np.repeat((R * np.cos(th) + height - R)[:, None], seg, 1)
        x, y = rad * np.cos(ph), rad * np.sin(ph) - rng.uniform(.03, .11) * (z / height)   # leans downhill (-y)
        v = np.stack([x, y, z], -1).reshape(-1, 3)
        i, k = np.meshgrid(np.arange(rings - 1), np.arange(seg), indexing='ij')
        a, b = (i * seg + k).ravel(), (i * seg + (k + 1) % seg).ravel()
        o = bpy.data.objects.new(f'Dew {c:02d}', mesh(f'Dew {c:02d}', v, np.stack([a, a + seg, b + seg, b], 1), water))
        coll.objects.link(o)
    return coll


def geometry_group(name):
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    t = Tree(g)
    return g, t, t('NodeGroupInput')


def named(t, name, kind):
    return t('GeometryNodeInputNamedAttribute', {'Name': name}, data_type=kind)


def scatter(name, points, rotations, scales, coll_or_obj, parent, where, pick=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(points).tolist(), [], [])
    me.attributes.new('turn', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(rotations, np.float32).ravel())
    me.attributes.new('size', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(scales, np.float32).ravel())
    if pick is not None:
        me.attributes.new('shape', 'INT', 'POINT').data.foreach_set('value', np.asarray(pick, np.int32))
    o = add(name, me, where, parent)
    g, t, geo = geometry_group(name)
    if pick is None:
        source = t('GeometryNodeObjectInfo', {'Object': coll_or_obj}, None).outputs['Geometry']
        extra = {}
    else:
        source = t('GeometryNodeCollectionInfo', {'Collection': coll_or_obj, 'Separate Children': True, 'Reset Children': True})
        extra = {'Pick Instance': True, 'Instance Index': named(t, 'shape', 'INT')}
    inst = t('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': source, 'Scale': named(t, 'size', 'FLOAT_VECTOR'),
                                              'Rotation': t('FunctionNodeEulerToRotation', {0: named(t, 'turn', 'FLOAT_VECTOR')}), **extra})
    t('NodeGroupOutput', {0: inst}, None)
    t.finish()
    o.modifiers.new(name, 'NODES').node_group = g
    return o


def tangent_frame(s, q):
    e = .04
    ds, dq = surface(s + e, q) - surface(s - e, q), surface(s, q + e) - surface(s, q - e)
    ds /= np.linalg.norm(ds)
    n = np.cross(dq, ds)
    n /= np.linalg.norm(n)
    if n @ frame(s)[3] < 0:
        n = -n
    return ds, n


def relief_at(s, q):
    i, j = int(np.clip(s * 30, 0, relief.shape[0] - 1)), int(np.clip((q + Q_MAX) * 30, 0, relief.shape[1] - 1))
    return float(relief[i, j]) * min(1, max(.12, s / 4))


dew = np.load(ROOT / 'maps' / 'dew.npz')
pts, rot, size, pick = [], [], [], []
for s, q, r in dew['beads']:
    if s > 32:
        continue
    up, n = tangent_frame(s, q)
    # Gravity along the skin sets which way each bead sags.
    down = np.array([0, 0, -1.]) - n * -n[2]
    y = -down / np.linalg.norm(down)
    x = np.cross(y, n)
    m = Matrix(np.stack([x, y, n], 1).tolist())
    p = surface(s, q, relief_at(s, q)) - n * r * .05
    pts.append((p - ANCHOR) * MM)
    rot.append(tuple(m.to_euler()))
    k = rng.uniform(.92, 1.08)
    size.append((r * MM * k, r * MM / k, r * MM * (rng.uniform(.9, 1.05) if r > .12 else 1.1)))
    pick.append(int(rng.integers(0, 10)))
shapes = bead_prototypes()
scatter('Dew', pts, rot, size, shapes, pivot, WATER, pick)

ball = bpy.data.objects.new('Edge bead shape', None)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
tmp = bpy.context.object
ball_mesh = tmp.data
bpy.data.objects.remove(tmp)
ball_mesh.materials.append(water)
ball_mesh.polygons.foreach_set('use_smooth', np.ones(len(ball_mesh.polygons), bool))
ball = bpy.data.objects.new('Edge bead shape', ball_mesh)
pts, rot, size = [], [], []
for s, q, r in dew['margin']:
    if s < 32:
        pts.append((surface(s, q) + [0, 0, -.45 * r] - ANCHOR) * MM)
        rot.append((0, 0, 0))
        size.append((r * MM, r * MM, r * MM * 1.08))
scatter('Edge beads', pts, rot, size, ball, pivot, WATER)

# ---------------------------------------------------------------- hairs
v = np.array([[1, 0, 0], [-.5, .87, 0], [-.5, -.87, 0], [.55, .0, .5], [-.28, .48, .5], [-.28, -.48, .5], [.35, 0, 1]], float)
v[3:6, 0] += .8
v[6, 0] += 2.6
fc = [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5), (3, 4, 6), (4, 5, 6), (5, 3, 6)]
hair = bpy.data.objects.new('Hair shape', mesh('Hair shape', v, fc, hair_mat))
pts, rot, size = [], [], []
for i in range(3600):
    edge = i % 3 == 0
    s = rng.uniform(1.5, 26)
    side = rng.choice([-1, 1])
    w = float(half_width(s, side))
    q = side * w if edge else rng.uniform(-w, w)
    up, n = tangent_frame(s, q)
    out = np.cross(up, n) * side
    out *= np.sign(out @ (surface(s, side * w) - surface(s, side * w * .9)))
    aim = (out * 1.0 + n * .4 - up * .7) if edge else (n - up * .55)
    aim = aim + rng.normal(0, .22, 3)
    e = Vector(aim).to_track_quat('Z', 'Y').to_euler()
    pts.append((surface(s, q, 0 if edge else relief_at(s, q)) - ANCHOR) * MM)
    rot.append((e.x, e.y, e.z))
    length = rng.uniform(.10, .30) * (1.0 if edge else .75)
    size.append((.0055 * MM, .0055 * MM, length * MM))
scatter('Leaf hairs', pts, rot, size, hair, pivot, LEAF)

# ---------------------------------------------------------------- water: one mesh per frame
frames = np.load(ROOT / 'maps' / 'water_frames.npz')
stack = bpy.data.collections.new('Water frames')
for f in range(N):
    V, D, Fc = frames[f'v{f}'], frames[f'd{f}'], frames[f'f{f}']
    a, b = V[Fc[:, 0]] - V[Fc[:, 2]], V[Fc[:, 1]] - V[Fc[:, 3]]
    Fc = Fc[np.linalg.norm(np.cross(a, b), axis=1) > 1e-7]
    me = mesh(f'Water {f + 1:03d}', V * MM, Fc, water)
    me.attributes.new('velocity', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', (D * MM).ravel())
    stack.objects.link(bpy.data.objects.new(f'Water {f + 1:03d}', me))
me = bpy.data.meshes.new('Falling water')
me.from_pydata([(0, 0, 0)], [], [])
drip = add('Falling water', me, WATER)
g, t, geo = geometry_group('Pick water frame')
now = t('GeometryNodeInputSceneTime', None, None).outputs['Frame']
index = t.math('FLOORED_MODULO', t.math('SUBTRACT', t.math('ROUND', now), 1.0), float(N))
source = t('GeometryNodeCollectionInfo', {'Collection': stack, 'Separate Children': True, 'Reset Children': True})
inst = t('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': source, 'Pick Instance': True, 'Instance Index': index})
t('NodeGroupOutput', {0: t('GeometryNodeRealizeInstances', {0: inst})}, None)
t.finish()
drip.modifiers.new('Pick water frame', 'NODES').node_group = g

# ---------------------------------------------------------------- background plants
P, F, UV = blade(300, 150, 42.0, relief)
centre = surface(16.0, 0.0)
far_mesh = mesh('Leaf, distant', (P - centre) * MM, F, back_mat, UV)


def far_leaf(at, turn, scale):
    o = add('Leaf, distant', far_mesh, BACK)
    o.location, o.rotation_euler, o.scale = at, [radians(a) for a in turn], (scale,) * 3
    return o


far_leaf((2.55, 5.6, .75), (8, 16, -20), 1.1)
far_leaf((3.9, 10.5, -1.1), (-6, 44, 25), 1.35)
far_leaf((1.55, 9.5, 2.35), (12, -26, 35), 1.3)
far_leaf((-3.1, 19.0, 3.3), (-10, 74, -25), 1.25)
far_leaf((5.6, 13.0, 1.6), (4, 5, 60), 1.8)


def twig(points, radius):
    cu = bpy.data.curves.new('Twig', 'CURVE')
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = '3D', radius, 5
    sp = cu.splines.new('NURBS')
    sp.points.add(len(points) - 1)
    for p, c in zip(sp.points, points):
        p.co = (*c, 1)
    sp.use_endpoint_u, sp.order_u = True, 4
    cu.materials.append(twig_mat)
    add('Twig', cu, BACK)


twig([(5.2, 6.2, 3.6), (3.9, 6.8, 2.2), (2.75, 7.4, .9), (2.95, 8.0, -.6), (2.2, 8.8, -2.9)], .042)
twig([(-4.8, 12, 3.4), (-2.2, 11.6, 2.9), (.4, 11, 2.7), (2.4, 10, 3.3)], .07)

# ---------------------------------------------------------------- drifting mist specks, looping
pts = np.stack([rng.uniform(-3.6, 3.6, 190), rng.uniform(-1.5, 9, 190), rng.uniform(-2.2, 2.2, 190)], 1)
keep = ~((np.abs(pts[:, 0]) < .5) & (np.abs(pts[:, 1]) < .5))
pts = pts[keep]
r = .0008 + .0026 * rng.random(len(pts)) ** 3
o = scatter('Mist specks', pts, np.zeros((len(pts), 3)), np.repeat(r[:, None], 3, 1),
            bpy.data.objects.new('Speck shape', ball_mesh.copy()), None, BACK)
speck = [n for n in o.modifiers[0].node_group.nodes if n.type == 'OBJECT_INFO'][0].inputs['Object'].default_value
speck.data.materials.clear()
speck.data.materials.append(mote_mat)
nt = o.modifiers[0].node_group
t = Tree.__new__(Tree)
t.t = nt
inst = [n for n in nt.nodes if n.type == 'INSTANCE_ON_POINTS'][0]
geo = [n for n in nt.nodes if n.type == 'GROUP_INPUT'][0].outputs[0]
phase = t.math('MULTIPLY', t.math('SUBTRACT', t('GeometryNodeInputSceneTime', None, None).outputs['Frame'], 1.0), 2 * pi / N)
seed = t.math('MULTIPLY', t('GeometryNodeInputIndex'), 2.3999)
a = t.math('ADD', phase, seed)
b = t.math('ADD', phase, t.math('MULTIPLY', seed, 1.7))
drift = t('ShaderNodeCombineXYZ', {0: t.math('MULTIPLY', t.math('SINE', a), .16), 1: t.math('MULTIPLY', t.math('COSINE', b), .12),
                                   2: t.math('MULTIPLY', t.math('COSINE', a), .10)})
nt.links.new(t('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': drift}), inst.inputs['Points'])
t.finish()
o.visible_shadow = False

# ---------------------------------------------------------------- light
w = sc.world = bpy.data.worlds.new('Forest at dawn')
w.use_nodes = True
t = Tree(w.node_tree)
env = bpy.data.images.load(str(ROOT / 'maps' / 'forest.hdr'))
direction = t('ShaderNodeTexCoord', None, None).outputs['Generated']
t('ShaderNodeOutputWorld', {'Surface': t('ShaderNodeBackground', {'Color': t('ShaderNodeTexEnvironment', {'Vector': direction}, image=env, interpolation='Cubic'),
                                                                  'Strength': 1.0})}, None)
t.finish()


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def lamp(name, kind, at, target, power, colour, **kw):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = power, colour
    for k, v in kw.items():
        setattr(d, k, v)
    o = add(name, d, LIGHT)
    o.location = at
    aim(o, target)
    # The painted sky supplies every reflection, so no lamp shows up as a shape in the water.
    o.visible_camera = o.visible_glossy = o.visible_transmission = False
    return o


sun = lamp('Low sun', 'AREA', (-9, 13, 12), (.4, 0, .8), 5200, (1, .83, .52), shape='DISK', size=2.2)
lamp('Sun through a gap', 'SPOT', (-5.5, 13, 9), (2.4, 5.5, -1.0), 3600, (1, .80, .46), spot_size=radians(13), spot_blend=.7, shadow_soft_size=.25)
lamp('Open sky', 'AREA', (-7, -9, 9), (.3, 0, .8), 420, (.74, .90, 1), shape='DISK', size=6)
for o in LIGHT.objects:
    o.data.volume_factor = 1.0
bpy.data.objects['Open sky'].data.volume_factor = 0.0

m, t = material('Morning mist', (.5, .6, .6))
pos = t('ShaderNodeNewGeometry')
cloud = t('ShaderNodeTexNoise', {'Vector': t('ShaderNodeVectorMath', {0: pos, 1: (.22, .12, .34)}, operation='MULTIPLY'), 'Scale': 1.0, 'Detail': 2.0})
density = t.math('MULTIPLY', t('ShaderNodeMapRange', {0: cloud, 1: .36, 2: .68, 3: .2, 4: 1.0}), .0028)
t('ShaderNodeOutputMaterial', {'Volume': t('ShaderNodeVolumeScatter', {'Color': (.86, .96, .93, 1), 'Density': density, 'Anisotropy': .55})}, None)
t.finish()
x0, x1, y0, y1, z0, z1 = -8, 9, 1.8, 15, -6, 8
box = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
mist = add('Morning mist', mesh('Morning mist', box, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, smooth=False), BACK)
mist.display_type = 'WIRE'

# ---------------------------------------------------------------- camera
cam = bpy.data.cameras.new('Macro')
c = sc.camera = add('Macro camera', cam, LIGHT)
DIST, WIDE = 30.0, 5.7
c.location = (.42, -DIST, -.22)
c.rotation_euler = (pi / 2, 0, 0)
cam.sensor_width, cam.lens = 36, 36 * DIST / WIDE
cam.clip_end = 500
cam.dof.use_dof = True
cam.dof.focus_distance = DIST - .06
cam.dof.aperture_fstop = cam.lens * 1e-3 / .50
cam.dof.aperture_blades = 9
cam.dof.aperture_rotation = radians(12)

# ---------------------------------------------------------------- render
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
r.fps, sc.frame_start, sc.frame_end = 30, 1, N
r.use_persistent_data = True
r.use_motion_blur, r.motion_blur_shutter = True, .40
r.image_settings.file_format, r.image_settings.color_depth, r.image_settings.compression = 'PNG', '16', 15
r.filepath = '//frames/first_light_####'
cy = sc.cycles
cy.samples, cy.adaptive_threshold, cy.adaptive_min_samples = 160, .015, 32
cy.use_denoising, cy.denoiser, cy.denoising_prefilter = True, 'OPENIMAGEDENOISE', 'ACCURATE'
cy.max_bounces, cy.transmission_bounces, cy.glossy_bounces, cy.diffuse_bounces = 14, 12, 6, 3
cy.transparent_max_bounces, cy.volume_bounces, cy.volume_biased = 16, 0, True
cy.sample_clamp_indirect, cy.blur_glossy = 20, .2
cy.caustics_refractive = cy.caustics_reflective = False
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.view_settings.exposure = 0.3

g = sc.compositing_node_group = bpy.data.node_groups.new('Lens and grade', 'CompositorNodeTree')
g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
t = Tree(g)
img = t('CompositorNodeRLayers', None, None).outputs['Image']
img = t('CompositorNodeGlare', {'Image': img, 'Type': 'Bloom', 'Quality': 'High', 'Threshold': 1.6, 'Strength': .22, 'Size': .55})
img = t('CompositorNodeLensdist', {'Image': img, 'Dispersion': .0022, 'Fit': True})
t('NodeGroupOutput', {0: img}, None)
t.finish()

sc.frame_set(133)
bpy.context.window.workspace.name = 'First Light'
for a in bpy.context.screen.areas:
    if a.type == 'VIEW_3D':
        sp = a.spaces.active
        sp.overlay.show_overlays = False
        sp.shading.color_type = 'MATERIAL'
        sp.shading.background_type = 'VIEWPORT'
        sp.shading.background_color = (.008, .025, .022)
        sp.region_3d.view_perspective = 'CAMERA'
bpy.context.view_layer.update()
print('scene', sc.statistics(bpy.context.view_layer))
bpy.ops.file.pack_all()
dest = ROOT / sys.argv[-1]
assert dest.parent == ROOT and dest.suffix == '.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
