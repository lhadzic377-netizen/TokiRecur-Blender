"""Builds the shark in the current Blender scene: meshes, materials and a swimming rig."""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

CACHE = Path(__file__).resolve().parents[1] / 'cache'
SPINE = [0.95, 1.35, 1.75, 2.15, 2.55, 2.92, 3.26, 3.56, 3.84, 4.10, 4.34, 4.64]
HINGE = (.80, 0, -.185)
REST_OPEN = np.radians(32)


def mesh_object(name, v, f, mat, coll, smooth=True):
    me = bpy.data.meshes.new(name)
    k = f.shape[1]
    me.vertices.add(len(v)); me.vertices.foreach_set('co', np.asarray(v, np.float32).ravel())
    me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel().astype(np.int32))
    me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, k, dtype=np.int32))
    me.update(calc_edges=True); me.validate()
    me.polygons.foreach_set('use_smooth', np.full(len(me.polygons), smooth))
    if mat:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def attribute(ob, name, data):
    data = np.asarray(data, np.float32)
    vec = data.ndim == 2
    a = ob.data.attributes.new(name, 'FLOAT_VECTOR' if vec else 'FLOAT', 'POINT')
    a.data.foreach_set('vector' if vec else 'value', data.ravel())


class Nodes:
    """Small helper so shader graphs read like expressions."""

    def __init__(self, tree):
        self.t = tree

    def add(self, kind, **props):
        ins = props.pop('ins', {})
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in ins.items():
            self.put(n.inputs[k], v)
        return n

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif v is not None:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.add('ShaderNodeMath', operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, out=0, scale=None):
        n = self.add('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a); self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs[out]

    def step(self, x, lo, hi, a=0., b=1., kind='SMOOTHSTEP'):
        n = self.add('ShaderNodeMapRange', interpolation_type=kind)
        for i, v in enumerate((x, lo, hi, a, b)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        n = self.add('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else (*a, 1))
        self.put(n.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else (*b, 1))
        return n.outputs[2]

    def noise(self, vec, scale, detail=4, rough=.55, distort=0.):
        return self.add('ShaderNodeTexNoise', ins={'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': distort}).outputs[0]

    def attr(self, name, vec=False):
        return self.add('ShaderNodeAttribute', attribute_name=name).outputs[1 if vec else 2]


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    n = Nodes(m.node_tree)
    out = n.add('ShaderNodeOutputMaterial')
    return m, n, out


def finish(n, out, shader, wrap):
    n.put(out.inputs[0], wrap(n, shader) if wrap else shader)


def skin_material(wrap):
    m, n, out = material('Shark Skin')
    p = n.attr('orig', True)
    shade, lining = n.attr('shade'), n.attr('lining')
    x = n.add('ShaderNodeSeparateXYZ', ins={0: p}).outputs[0]
    # Dark back to pale belly: a ragged edge with loose flecks, as on a real white shark.
    big, mid, fine = n.noise(p, 3.2, 5), n.noise(p, 17, 6, .62, .5), n.noise(p, 85, 5, .6)
    edge = n.math('ADD', n.math('ADD', shade, n.math('MULTIPLY_ADD', big, .16, -.08)),
                  n.math('ADD', n.math('MULTIPLY_ADD', mid, .13, -.065), n.math('MULTIPLY_ADD', fine, .05, -.025)))
    dark = n.step(edge, -.012, .030)
    back = n.mix(n.step(n.noise(p, 6, 7, .65), .3, .72), (.070, .078, .082), (.165, .172, .168))
    back = n.mix(n.step(n.noise(p, 48, 6, .7), .52, .78, 0, .5), back, (.235, .236, .225))
    belly = n.mix(n.step(n.noise(p, 9, 6, .6), .35, .7), (.44, .45, .43), (.62, .63, .60))
    belly = n.mix(n.step(n.noise(p, 34, 8, .72), .48, .70, 0, .55), belly, (.22, .22, .205))
    # Grime and old wear run back along the body; nothing this size is clean.
    run = n.noise(n.vmath('MULTIPLY', p, (.35, 1.6, 1.6)), 30, 9, .72, .6)
    belly = n.mix(n.step(run, .50, .70, 0, .62), belly, (.17, .18, .17))
    belly = n.mix(n.step(n.noise(p, 150, 6, .75), .56, .72, 0, .45), belly, (.16, .165, .16))
    col = n.mix(dark, belly, back)
    # Old scratches, long and pale, painted from the side.
    scar = n.add('ShaderNodeTexImage', interpolation='Cubic', extension='CLIP')
    scar.image = scar_image()
    s = n.add('ShaderNodeSeparateXYZ', ins={0: p}).outputs
    uv = n.add('ShaderNodeCombineXYZ', ins={0: n.math('DIVIDE', s[0], 4.7), 1: n.math('MULTIPLY_ADD', s[2], 1 / 1.175, .5)}).outputs[0]
    n.put(scar.inputs[0], uv)
    sc = n.math('MULTIPLY', scar.outputs[0], n.step(n.math('ABSOLUTE', s[1]), .05, .10))
    col = n.mix(n.math('MULTIPLY', sc, .55), col, n.mix(dark, (.33, .31, .29), (.26, .26, .25)))
    # Sensory pores speckle the snout.
    vor = n.add('ShaderNodeTexVoronoi', feature='F1', ins={'Vector': n.vmath('ADD', p, n.vmath('SCALE', n.add('ShaderNodeTexNoise', ins={'Vector': p, 'Scale': 30.}).outputs[1], scale=.02)), 'Scale': 88., 'Randomness': 1.}).outputs[0]
    head = n.math('MULTIPLY', n.step(x, .42, .10), n.step(n.noise(p, 11, 2), .40, .62))
    pore = n.math('MULTIPLY', n.step(vor, .25, .12), head)
    col = n.mix(n.math('MULTIPLY', pore, .72), col, (.035, .036, .036))
    # Creases fan out from the lips, tightest where the jaw folds.
    cr = n.attr('crease')
    wav = n.math('ADD', n.math('MULTIPLY', cr, 330.), n.math('MULTIPLY', n.noise(p, 7, 4), 16.))
    line = n.step(n.math('SINE', wav), .45, .98)
    line = n.math('MULTIPLY', line, n.math('MULTIPLY', n.math('MULTIPLY', n.step(cr, .150, .03), n.step(cr, .004, .016)), n.step(n.noise(p, 12, 3), .38, .58)))
    line = n.math('MULTIPLY', line, n.step(x, .80, .62))
    col = n.mix(n.math('MULTIPLY', line, .62), col, (.075, .080, .080))
    # Wet pink-grey mouth that sinks to near black in the throat.
    flesh = n.mix(n.step(n.noise(p, 13, 6, .6), .3, .75), (.20, .105, .098), (.42, .29, .27))
    flesh = n.mix(n.step(x, .52, .98), flesh, (.028, .010, .011))
    lin = n.step(n.math('ADD', lining, n.math('MULTIPLY_ADD', mid, .3, -.15)), .25, .8)
    col = n.mix(lin, col, flesh)
    ridge = n.math('SINE', n.math('MULTIPLY_ADD', x, 150, n.math('MULTIPLY', n.noise(p, 9, 2), 9)))
    dent = n.noise(n.vmath('MULTIPLY', p, (1, 2.4, 2.4)), 420, 2, .6)
    height = n.math('ADD', n.math('MULTIPLY', dent, .00055), n.math('MULTIPLY', n.noise(p, 60, 7, .66), .0042))
    height = n.math('ADD', height, n.math('MULTIPLY', pore, -.0016))
    height = n.math('ADD', height, n.math('MULTIPLY', sc, -.0014))
    height = n.math('ADD', height, n.math('MULTIPLY', line, -.0026))
    height = n.math('ADD', height, n.math('MULTIPLY', n.math('MULTIPLY', ridge, lin), .0022))
    bump = n.add('ShaderNodeBump', ins={'Height': height, 'Distance': 1., 'Strength': .8}).outputs[0]
    rough = n.math('ADD', n.math('MULTIPLY_ADD', n.noise(p, 26, 5, .6), .26, .36), n.math('MULTIPLY', lin, -.18))
    b = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': col, 'Roughness': rough, 'IOR': 1.42, 'Specular IOR Level': .32, 'Normal': bump})
    finish(n, out, b.outputs[0], wrap)
    return m


def scar_image():
    """Hand-placed scratches in side view, 4.7 x 1.175 m."""
    if 'Shark Scars' in bpy.data.images:
        return bpy.data.images['Shark Scars']
    W, H = 4096, 1024
    a = np.zeros((H, W), np.float32)
    rng = np.random.default_rng(12)
    px = W / 4.7

    def stroke(x, z, ang, length, width, power, bend):
        t = np.linspace(0, 1, int(length * px * 1.4))
        th = ang + bend * (t - .5)
        xs = (x + np.cumsum(np.cos(th)) * length / len(t)) * px
        zs = (z / 1.175 + .5) * H + np.cumsum(np.sin(th)) * length / len(t) * px
        w = width * px * np.sin(np.pi * np.clip(t, .02, .98)) ** .6 * (1 + .35 * np.interp(t, np.linspace(0, 1, 14), rng.normal(0, 1, 14)))
        r = int(width * px * 3) + 2
        for cx, cz, ww in zip(xs, zs, np.maximum(w, .7)):
            i, j = int(cx), int(cz)
            if r < i < W - r and r < j < H - r:
                yy, xx = np.mgrid[j - r:j + r + 1, i - r:i + r + 1]
                g = power * np.exp(-((xx - cx) ** 2 + (yy - cz) ** 2) / ww ** 2)
                a[j - r:j + r + 1, i - r:i + r + 1] = np.maximum(a[j - r:j + r + 1, i - r:i + r + 1], g)

    for k in range(5):
        stroke(.16 + k * .022, .035 + k * .012, -.5 + rng.normal(0, .1), rng.uniform(.10, .2), .0022, .9, .4)
    for _ in range(26):
        stroke(rng.uniform(.1, .9), rng.uniform(-.2, .2), rng.normal(-.2, .7), rng.uniform(.03, .13), .0014, rng.uniform(.3, .8), rng.normal(0, .5))
    for _ in range(34):
        stroke(rng.uniform(1.0, 4.0), rng.uniform(-.32, .36), rng.normal(0, .5), rng.uniform(.06, .5), rng.uniform(.0013, .0035), rng.uniform(.3, .85), rng.normal(0, .6))
    im = bpy.data.images.new('Shark Scars', W, H, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((H, W, 4), np.float32); rgba[..., :3] = np.clip(a, 0, 1)[..., None]
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


def tooth_material(wrap):
    m, n, out = material('Shark Teeth')
    p = n.attr('orig', True)
    root = n.attr('root')
    col = n.mix(n.step(n.noise(p, 40, 5), .3, .75), (.74, .72, .64), (.60, .56, .46))
    col = n.mix(n.step(root, .30, -.02), col, (.42, .27, .22))
    b = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': col, 'Roughness': .22, 'IOR': 1.55, 'Subsurface Weight': .12, 'Subsurface Scale': .006})
    finish(n, out, b.outputs[0], wrap)
    return m


def gum_material(wrap):
    m, n, out = material('Shark Gums')
    p = n.attr('orig', True)
    col = n.mix(n.step(n.noise(p, 26, 7, .65), .3, .72), (.20, .115, .108), (.46, .35, .325))
    h = n.math('ADD', n.math('MULTIPLY', n.noise(p, 70, 5, .6), .006), n.math('MULTIPLY', n.noise(p, 260, 3), .0012))
    bump = n.add('ShaderNodeBump', ins={'Height': h, 'Distance': 1., 'Strength': .9}).outputs[0]
    b = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': col, 'Roughness': .26, 'IOR': 1.42, 'Normal': bump, 'Subsurface Weight': .10, 'Subsurface Scale': .008})
    finish(n, out, b.outputs[0], wrap)
    return m


def eye_material(wrap):
    m, n, out = material('Shark Eye')
    g = n.add('ShaderNodeNewGeometry')
    f = n.math('ABSOLUTE', n.add('ShaderNodeSeparateXYZ', ins={0: n.attr('orig', True)}).outputs[1])
    col = n.mix(n.step(f, .72, .80), (.022, .021, .022), (.004, .004, .005))
    b = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': col, 'Roughness': .06, 'IOR': 1.5, 'Coat Weight': 1., 'Coat Roughness': .02})
    finish(n, out, b.outputs[0], wrap)
    return m


def spine_weights(x):
    """Smooth blend between neighbouring spine bones."""
    mids = np.array([(a + b) / 2 for a, b in zip(SPINE[:-1], SPINE[1:])])
    mids[0] = 1.05
    u = np.interp(x, mids, np.arange(len(mids)))
    i = np.minimum(u.astype(int), len(mids) - 2)
    t = u - i
    t = t * t * (3 - 2 * t)
    w = np.zeros((len(mids), len(x)), np.float32)
    w[i, np.arange(len(x))] = 1 - t
    w[i + 1, np.arange(len(x))] += t
    return w


def bind(ob, weights, rig):
    for name, w in weights.items():
        g = ob.vertex_groups.new(name=name)
        q = np.round(np.clip(w, 0, 1) * 100).astype(int)
        for k in np.unique(q):
            if k:
                g.add(np.flatnonzero(q == k).tolist(), k / 100, 'REPLACE')
    ob.parent = rig
    md = ob.modifiers.new('Swim', 'ARMATURE')
    md.object = rig


def armature(coll):
    arm = bpy.data.armatures.new('Shark Rig')
    rig = bpy.data.objects.new('Shark Rig', arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(name, a, b, parent=None, roll=(0, 0, 1)):
        e = arm.edit_bones.new(name)
        e.head, e.tail = a, b
        e.align_roll(Vector(roll))
        e.parent = parent
        return e

    root = bone('root', (1.75, 0, .9), (2.1, 0, .9))
    prev = root
    for i, (a, b) in enumerate(zip(SPINE[:-1], SPINE[1:])):
        prev = bone(f'spine{i:02d}', (a, 0, 0), (b, 0, 0), prev)
    first = arm.edit_bones['spine00']
    head = bone('head', (.98, 0, 0), (0, 0, 0), first)
    bone('jaw', HINGE, (.16, 0, -.30), head)
    bone('maxilla', (.62, 0, -.10), (.12, 0, -.10), head)
    for s, y in (('L', 1), ('R', -1)):
        bone('pec' + s, (1.55, .30 * y, -.28), (1.95, 1.1 * y, -.72), arm.edit_bones['spine01'])
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones:
        b.rotation_mode = 'XYZ'
    return rig


def tuck(p, x, jaw):
    """Lower jaw sits just inside the upper one towards the corners of the mouth. x: position when closed."""
    p = p.copy()
    s = lambda a, b: (lambda u: u * u * (3 - 2 * u))(np.clip((x - a) / (b - a), 0, 1))
    p[:, 1] *= 1 - .115 * s(.26, .54) * (1 - s(.66, .86)) * jaw
    return p


def boundary(x):
    """Height of the line between dark back and pale belly."""
    return np.interp(x, [0, .10, .25, .42, .70, 1.0, 1.4, 2.0, 2.8, 3.5, 4.1, 4.6], [-.040, -.022, -.012, -.028, -.045, -.030, -.075, -.115, -.090, -.055, -.05, -.05])


def build(coll, wrap=None):
    d = np.load(CACHE / 'shark.npz')
    mats = dict(skin=skin_material(wrap), teeth=tooth_material(wrap), gum=gum_material(wrap), eye=eye_material(wrap))
    rig = armature(coll)
    orig, jaw = d['orig'], d['jaw']
    v = tuck(d['v'], orig[:, 0], jaw)
    body = mesh_object('Shark Body', v, d['f'], mats['skin'], coll)
    attribute(body, 'orig', orig); attribute(body, 'lining', d['lining']); attribute(body, 'crease', d['crease'])
    attribute(body, 'shade', orig[:, 2] - boundary(orig[:, 0]))
    names = [f'spine{i:02d}' for i in range(len(SPINE) - 1)]

    def spine(x):
        sw = spine_weights(x)
        hd = np.clip((1.22 - x) / .42, 0, 1); hd = hd * hd * (3 - 2 * hd)
        w = {k: sw[i] * (1 - hd) for i, k in enumerate(names)}
        w['head'] = hd
        return w

    w = spine(v[:, 0])
    lipz = -.122 - .063 * np.clip((v[:, 0] - .2) / .6, -.5, 1.2)
    mx = np.exp(-(np.clip(v[:, 2] - lipz, 0, 9) / .055) ** 2) * np.clip((.78 - v[:, 0]) / .25, 0, 1) * (1 - jaw) * (v[:, 2] > lipz - .03)
    w = {k: a * (1 - jaw) * (1 - mx) for k, a in w.items()}
    w['jaw'], w['maxilla'] = jaw, mx * (1 - jaw)
    bind(body, w, rig)
    # Skin at the corner of the mouth stretches as one sheet; plain bone weights leave a ledge there.
    cheek = np.exp(-((v[:, 0] - .80) / .16) ** 4 - ((v[:, 2] + .22) / .20) ** 4) * np.clip((np.abs(v[:, 1]) - .16) / .08, 0, 1) * (1 - np.clip(d['lining'] * 2, 0, 1))
    g = body.vertex_groups.new(name='cheek')
    q = np.round(cheek * 50).astype(int)
    for k in np.unique(q):
        if k:
            g.add(np.flatnonzero(q == k).tolist(), k / 50, 'REPLACE')
    sm = body.modifiers.new('Cheek', 'SMOOTH')
    sm.factor, sm.iterations, sm.vertex_group = .5, 260, 'cheek'
    parts = [body]
    for k in ('upper', 'lower'):
        bone = 'maxilla' if k == 'upper' else 'jaw'
        for group, mat in (('teeth', 'teeth'), ('gum', 'gum')):
            a = d[f'{group}_{k}_v']
            if k == 'lower':
                c, s_ = np.cos(REST_OPEN), np.sin(REST_OPEN)
                a = tuck(a, HINGE[0] + c * (a[:, 0] - HINGE[0]) + s_ * (a[:, 2] - HINGE[2]), 1.)
            ob = mesh_object(f'Shark {group.title()} {k.title()}', a, d[f'{group}_{k}_f'], mats[mat], coll)
            attribute(ob, 'orig', a)
            if group == 'teeth':
                per = 2 * 15 * 17
                h = np.tile(np.repeat(np.linspace(-.28, 1, 15), 17), len(a) * 2 // per)
                attribute(ob, 'root', h[:len(a)])
            bind(ob, {bone: np.ones(len(a), np.float32)}, rig)
            parts.append(ob)
    for k in [k[4:-2] for k in d.files if k.startswith('fin_') and k.endswith('_v')]:
        a = d[f'fin_{k}_v']
        ob = mesh_object('Shark Fin ' + k, a, d[f'fin_{k}_f'], mats['skin'], coll)
        attribute(ob, 'orig', a); attribute(ob, 'lining', np.zeros(len(a), np.float32)); attribute(ob, 'crease', np.full(len(a), 9.))
        nv = np.empty(len(a) * 3, np.float32); ob.data.vertices.foreach_get('normal', nv); nz = nv.reshape(-1, 3)[:, 2]
        if k.startswith(('pec', 'pel')):
            tip = np.clip((np.abs(a[:, 1]) - 1.12) / .10, 0, 1) * 2.6 if k.startswith('pec') else 0
            sh = nz * .16 + tip * .16
        elif k == 'anal':
            sh = np.full(len(a), .05)
        else:
            sh = np.full(len(a), .20)
        attribute(ob, 'shade', sh)
        if k.startswith('pectoral'):
            t = np.clip((np.abs(a[:, 1]) - .30) / .22, 0, 1); t = t * t * (3 - 2 * t)
            wt = {q: u * (1 - t) for q, u in spine(a[:, 0]).items()}
            wt['pec' + k[-1]] = t.astype(np.float32)
        else:
            wt = spine(a[:, 0])
        bind(ob, wt, rig)
        parts.append(ob)
    for s, y in (('L', 1), ('R', -1)):
        n, m = 40, 56
        th, ph = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, m, endpoint=False), indexing='ij')
        unit = np.stack([np.sin(th) * np.cos(ph), np.cos(th), np.sin(th) * np.sin(ph)], -1).reshape(-1, 3)
        i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
        A, B = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
        c = np.array([.405, EYE_Y * y, .052])
        ob = mesh_object('Shark Eye ' + s, c + unit * [.0225, .0190, .0225], np.stack([A, B, B + m, A + m], 1), mats['eye'], coll)
        attribute(ob, 'orig', unit)
        bind(ob, {'head': np.ones(len(unit), np.float32)}, rig)
        parts.append(ob)
    return rig, parts


EYE_Y = .222


def turn(b, axis, ang):
    """Rotates a bone about an armature-space axis, from rest."""
    rest = b.bone.matrix_local.to_3x3()
    b.rotation_mode = 'QUATERNION'
    b.rotation_quaternion = (rest.inverted() @ Matrix.Rotation(ang, 3, Vector(axis)) @ rest).to_quaternion()


def pose(rig, phase, amp=1., jaw=0., bank=0., pec=0., lift=0., bite=0., feather=0.):
    """phase: tail-beat cycle; jaw: degrees open (0 closed); lift: snout raised, degrees."""
    B = rig.pose.bones
    lift, k = np.radians(lift), np.radians(jaw) - REST_OPEN
    # Travelling wave: small at the chest, strongest at the tail.
    ang = lambda i: amp * np.radians(1.0 + 12.5 * (i / 10) ** 1.6) * np.sin(2 * np.pi * (phase - i * .072))
    for i in range(len(SPINE) - 1):
        turn(B[f'spine{i:02d}'], (0, 0, 1), ang(i) + (bank if i < 7 else 0))
    b = B['head']
    q = Matrix.Rotation(lift, 3, 'Y') @ Matrix.Rotation(-amp * np.radians(3.2) * np.sin(2 * np.pi * (phase + .10)) - bank, 3, 'Z')
    rest = b.bone.matrix_local.to_3x3(); b.rotation_mode = 'QUATERNION'
    b.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion()
    turn(B['jaw'], (0, 1, 0), -k)
    turn(B['maxilla'], (0, 1, 0), 0)
    m = B['maxilla']
    m.location = m.bone.matrix_local.to_3x3().inverted() @ Vector((-.045 * bite, 0, -.040 * bite))
    for s, y in (('L', 1), ('R', -1)):
        b = B['pec' + s]
        rest = b.bone.matrix_local.to_3x3(); b.rotation_mode = 'QUATERNION'
        q = Matrix.Rotation(y * np.radians(pec + 3 * np.sin(2 * np.pi * phase * .5)), 3, 'X') @ Matrix.Rotation(np.radians(feather), 3, 'Y')
        b.rotation_quaternion = (rest.inverted() @ q @ rest).to_quaternion()
