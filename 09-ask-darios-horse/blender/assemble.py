"""Runs inside Blender: materials, eyes, hair, rig, blink shape and actions."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ROOT = "/home/lukehadzic/ask-darios-horse/"
CACHE = ROOT + "blender/cache/"
TEX = ROOT + "textures/"
BONES = ["body", "neck1", "neck2", "neck3", "head", "ear_L", "ear_R", "tail1", "tail2", "tail3"]
FLIP = np.array([1, -1, 1], np.float32)


def B(p):
    return Vector((p[0], -p[1], p[2]))


def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def drop(name):
    o = bpy.data.objects.get(name)
    if o:
        d = o.data
        bpy.data.objects.remove(o)
        if d and d.users == 0:
            {bpy.types.Mesh: bpy.data.meshes, bpy.types.Armature: bpy.data.armatures}[type(d)].remove(d)


def image(path, data=False):
    n = path.split("/")[-1]
    im = bpy.data.images.get(n)
    if im:
        im.filepath = path
        im.reload()
    else:
        im = bpy.data.images.load(path)
        im.name = n
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def fresh(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    out.location, b.location = (500, 0), (200, 0)
    nt.links.new(b.outputs[0], out.inputs[0])
    return m, nt, b


def web_material(name, part):
    m, nt, b = fresh(name)

    def tex(suffix, y, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(f"{TEX}{part}_{suffix}.png", data)
        t.location = (-500, y)
        return t
    nt.links.new(tex("color", 300, False).outputs["Color"], b.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-150, 0)
    nt.links.new(tex("orm", 0, True).outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = .36
    nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.location = (-150, -300)
    nm.uv_map = "UVMap"
    nt.links.new(tex("normal", -300, True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def hair_material(name, rough=.48, spec=.32):
    m, nt, b = fresh(name)
    c = nt.nodes.new("ShaderNodeVertexColor")
    c.layer_name = "Color"
    c.location = (-150, 0)
    nt.links.new(c.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = spec
    m.use_backface_culling = False
    return m


def raw_mesh(name, V, F, col):
    drop(name)
    F = F[:, ::-1]
    k = F.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", (V * FLIP).astype(np.float32).ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel().astype(np.int32))
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    return o


def set_weights(o, W, bones=BONES):
    o.vertex_groups.clear()
    order = np.argsort(-W, axis=1)[:, 4:]
    W = W.copy()
    np.put_along_axis(W, order, 0, 1)
    W /= W.sum(1, keepdims=True)
    Q = np.rint(W * 128).astype(int)
    for i, b in enumerate(bones):
        if not Q[:, i].any():
            continue
        g = o.vertex_groups.new(name=b)
        for v in np.unique(Q[:, i]):
            if v:
                g.add(np.nonzero(Q[:, i] == v)[0].tolist(), v / 128, "REPLACE")


def set_blink(o, D):
    if o.data.shape_keys:
        o.shape_key_clear()
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name="blink")
    co = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    k.points.foreach_set("co", co + (D * FLIP).astype(np.float32).ravel())
    k.value = 0


def hair(name, cache, mat, col):
    d = np.load(CACHE + cache)
    o = raw_mesh(name, d["V"], d["F"], col)
    a = o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([d["C"], np.ones((len(d["C"]), 1), np.float32)], 1).ravel())
    o.data.normals_split_custom_set_from_vertices((d["N"] * FLIP).tolist())
    o.data.materials.append(mat)
    set_weights(o, d["W"])
    if np.abs(d["B"]).max() > 0:
        set_blink(o, d["B"])
    return o


# ------------------------------------------------------------------------ eyes
def eye_texture(size=1024):
    y, x = np.mgrid[0:size, 0:size] / (size - 1) * 2 - 1
    R = .0258
    a, b = x * R, y * R - .0018
    rng = np.random.default_rng(3)
    ang = np.arctan2(b / .0140, a / .0172)
    ir = np.sqrt((a / .0172) ** 2 + (b / .0140) ** 2)
    pu = np.sqrt((a / .0108) ** 2 + (b / .0060) ** 2) + .03 * np.sin(ang * 7)

    def ss(e0, e1, v):
        t = np.clip((v - e0) / (e1 - e0), 0, 1)
        return t * t * (3 - 2 * t)
    fib = sum(rng.normal() * np.cos(k * ang + rng.random() * 6.28) for k in range(20, 150, 3)) / 7
    iris = np.stack([c * (1 + .20 * fib) * (1.12 - .55 * ir ** 3) for c in (62, 34, 19)], -1)
    dark = np.array([9, 6, 6.0])
    sclera = np.stack([np.full_like(a, c) for c in (46, 33, 28)], -1) * (1 + .5 * ss(.012, .024, np.abs(a)))[..., None]
    c = iris * (1 - ss(.86, 1.02, ir))[..., None] + sclera * ss(.90, 1.10, ir)[..., None]
    c = c * (1 - ss(1.30, .85, pu))[..., None] + dark * ss(1.30, .85, pu)[..., None]
    shade = 1 - .62 * ss(.004, .0145, b)
    c = np.clip(c * shade[..., None], 0, 255) / 255
    im = bpy.data.images.get("eye_color.png")
    if im:
        bpy.data.images.remove(im)
    im = bpy.data.images.new("eye_color.png", size, size)
    im.pixels.foreach_set(np.concatenate([c, np.ones((size, size, 1))], -1).astype(np.float32).ravel())
    im.filepath_raw = TEX + "eye_color.png"
    im.file_format = "PNG"
    im.save()


def eyes(col, C, N, A, U, R=.0256):
    eye_texture()
    m, nt, b = fresh("Horse_Eye")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = image(TEX + "eye_color.png")
    t.location = (-200, 0)
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .07
    b.inputs["Specular IOR Level"].default_value = .6
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = .02
    obs = []
    rings, seg = 40, 72
    for s, tag in ((1, "L"), (-1, "R")):
        th = np.linspace(0, math.radians(125), rings + 1)
        ph = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        V, UV = [], []
        for i, a in enumerate(th):
            r = R + .0007 * np.exp(-(a / .55) ** 4)
            for p in (ph if i else ph[:1]):
                la, lb, ln = r * np.sin(a) * np.cos(p), r * np.sin(a) * np.sin(p), r * np.cos(a)
                q = C + la * A + lb * U + ln * N
                V.append(q * np.array([s, 1, 1]))
                UV.append((la / R * .5 + .5, lb / R * .5 + .5))
        F = [(0, 1 + (j + 1) % seg, 1 + j) for j in range(seg)]
        for i in range(rings - 1):
            for j in range(seg):
                a0, a1 = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg
                F += [(a0, a1, a1 + seg), (a0, a1 + seg, a0 + seg)]
        V, F, UV = np.array(V), np.array(F), np.array(UV)
        # orient outwards in Blender space
        W = V * FLIP
        f0 = F[0]
        n = np.cross(W[f0[1]] - W[f0[0]], W[f0[2]] - W[f0[0]])
        if n @ (W[0] - (C * np.array([s, 1, 1]) * FLIP)) > 0:
            F = F[:, ::-1]
        o = raw_mesh("Horse_Eye_" + tag, V, F, col)
        uv = o.data.uv_layers.new(name="UVMap")
        li = np.empty(len(o.data.loops), np.int32)
        o.data.loops.foreach_get("vertex_index", li)
        uv.data.foreach_set("uv", UV[li].astype(np.float32).ravel())
        o.data.materials.append(m)
        wt = np.zeros((len(V), len(BONES)))
        wt[:, 4] = 1
        set_weights(o, wt)
        obs.append(o)
    return obs


# ------------------------------------------------------------------------- rig
def rig(col, hp, ear):
    """hp(x, u, v) maps head space to Blender space; ear = (base, tip) of the left ear."""
    drop("Horse_Rig")
    arm = bpy.data.armatures.new("Horse_Rig")
    o = bpy.data.objects.new("Horse_Rig", arm)
    col.objects.link(o)
    for s in bpy.context.selected_objects:
        s.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    e = arm.edit_bones
    N = [(0, .42, 1.38), (0, .60, 1.60), (0, .745, 1.78), (0, .875, 1.935)]
    T = [(0, -.845, 1.425), (0, -.915, 1.20), (0, -.945, .95), (0, -.955, .66)]
    spec = [("body", B((0, -.10, 1.25)), B(N[0]), None, False)]
    spec += [("neck%d" % (i + 1), B(N[i]), B(N[i + 1]), "body" if i == 0 else "neck%d" % i, True) for i in range(3)]
    spec += [("head", B(N[3]), hp(0, .42, -.07), "neck3", True)]
    for s, t in ((1, "L"), (-1, "R")):
        m = Vector((s, 1, 1))
        spec += [("ear_" + t, Vector(a * b for a, b in zip(ear[0], m)), Vector(a * b for a, b in zip(ear[1], m)), "head", False)]
    spec += [("tail%d" % (i + 1), B(T[i]), B(T[i + 1]), "body" if i == 0 else "tail%d" % i, i > 0) for i in range(3)]
    for n, h, t, p, con in spec:
        b = e.new(n)
        b.head, b.tail = h, t
        if p:
            b.parent = e[p]
            b.use_connect = con
        b.align_roll(Vector((1, 0, 0)).cross(t - h) if abs((t - h).normalized().x) < .5 else Vector((0, -1, 0)))
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.display_type = "STICK"
    o.show_in_front = True
    for pb in o.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return o


def bind(o, arm):
    o.parent = arm
    for m in [m for m in o.modifiers if m.type == "ARMATURE"]:
        o.modifiers.remove(m)
    m = o.modifiers.new("Rig", "ARMATURE")
    m.object = arm


FPS = 30


def turn(pb, pitch=0, yaw=0, roll=0, twist=0):
    """Degrees in armature space: pitch = nose down, yaw = towards the horse's left, roll about its length."""
    M = pb.bone.matrix_local.to_3x3()
    q = (Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((1, 0, 0), math.radians(pitch))
         @ Quaternion((0, 1, 0), math.radians(roll)))
    local = (M.inverted() @ q.to_matrix() @ M).to_quaternion()
    if twist:
        local = local @ Quaternion((0, 1, 0), math.radians(twist))
    return local


def action(arm, name, tracks, length):
    """tracks: {bone: [(frame, pitch, yaw, roll, twist), ...]}"""
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    ad = arm.animation_data or arm.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    for pb in arm.pose.bones:
        keys = tracks.get(pb.name, [(0, 0, 0, 0, 0), (length, 0, 0, 0, 0)])
        last = None
        for f, *r in keys:
            q = turn(pb, *r)
            if last is not None and q.dot(last) < 0:
                q.negate()
            last = q
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
    act.frame_range  # touch so the range is cached
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
    ad.action = None
    return act


def split(keys, shares, axis, lag=0, extra=None):
    """Spread one head gesture over the neck chain; lower bones move less and slightly earlier."""
    out = {}
    for i, (b, k) in enumerate(shares.items()):
        rows = []
        last = keys[-1][0]
        for f, v in keys:
            g = f if f in (0, last) else f + lag * i
            r = [0, 0, 0, 0]
            r[axis] = v * k
            if extra and b in extra:
                for ax, m in extra[b].items():
                    r[ax] += v * m
            rows.append((g, *r))
        out[b] = rows
    return out


def animations(arm):
    L = 78
    # YES: a small lift, then two and a half decaying dips led by the neck
    nod = [(0, 0), (7, -9), (17, 36), (28, -6), (39, 31), (50, -3), (60, 13), (L, 0)]
    t = split(nod, {"neck1": .13, "neck2": .20, "neck3": .22, "head": .45}, 0, lag=.8)
    for s, b in ((1, "ear_L"), (-1, "ear_R")):
        t[b] = [(0, 0, 0, 0, 0), (9, 8, 0, 0, 0), (19, -13, 0, 0, s * 6), (30, 9, 0, 0, 0), (41, -11, 0, 0, s * 6), (52, 5, 0, 0, 0), (63, -4, 0, 0, 0), (L, 0, 0, 0, 0)]
    t["tail1"] = [(0, 0, 0, 0, 0), (30, 0, 0, 5, 0), (56, 0, 0, -3, 0), (L, 0, 0, 0, 0)]
    yes = action(arm, "Yes", t, L)
    # NO: quick swings side to side, the head rolling against the neck
    shake = [(0, 0), (8, 27), (19, -31), (30, 29), (41, -24), (52, 14), (63, -5), (L, 0)]
    t = split(shake, {"neck1": .08, "neck2": .20, "neck3": .27, "head": .55}, 1, lag=1.0, extra={"head": {2: -.20}, "neck3": {0: .05}})
    for s, b in ((1, "ear_L"), (-1, "ear_R")):
        t[b] = [(0, 0, 0, 0, 0), (12, -4, 0, 11, 0), (23, -4, 0, -13, 0), (34, -4, 0, 12, 0), (45, -3, 0, -10, 0), (56, 0, 0, 6, 0), (L, 0, 0, 0, 0)]
    t["tail1"] = [(0, 0, 0, 0, 0), (18, 0, 0, 9, 0), (42, 0, 0, -10, 0), (62, 0, 0, 3, 0), (L, 0, 0, 0, 0)]
    no = action(arm, "No", t, L)
    # IDLE: an eight second loop of breathing sway, ear flicks and a lazy tail
    L = 240
    fr = range(0, L + 1, 20)
    w = 2 * math.pi / L
    t = {b: [(f, k * (1.5 * math.sin(2 * w * f) + .8 * math.sin(3 * w * f + .4) - .8 * math.sin(.4)),
              j * (1.6 * math.sin(w * f)), 0, 0) for f in fr]
         for b, k, j in (("neck1", .5, .3), ("neck2", .5, .5), ("neck3", .4, .5), ("head", .9, 1.0))}
    t["ear_L"] = [(0, 0, 0, 0, 0), (62, 0, 0, 0, 0), (68, 0, 0, 0, 42), (80, 0, 0, 0, 36), (92, 0, 0, 0, 0), (170, 0, 0, 0, 0), (174, 7, 0, 0, 12), (180, 0, 0, 0, 0), (L, 0, 0, 0, 0)]
    t["ear_R"] = [(0, 0, 0, 0, 0), (118, 0, 0, 0, 0), (126, 0, 0, 0, -46), (150, 0, 0, 0, -40), (162, 0, 0, 0, 0), (L, 0, 0, 0, 0)]
    for b, k, lag in (("tail1", 5, 0), ("tail2", 7, .7), ("tail3", 9, 1.4)):
        t[b] = [(f, 0, 0, k * (math.sin(2 * w * f - lag) + math.sin(lag)), 0) for f in fr]
    idle = action(arm, "Idle", t, L)
    ad = arm.animation_data
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)
    for a in (idle, yes, no):
        tr = ad.nla_tracks.new()
        tr.name = a.name
        st = tr.strips.new(a.name, 0, a)
        st.name = a.name
        tr.mute = a.name != "Idle"
    return idle, yes, no


def build():
    import sys
    g = np.load(CACHE + "rig_points.npz")
    horse, web = coll("Horse"), coll("Horse_Web_Export")
    U, Vv, P = g["HU"], g["HV"], g["POLL"]

    def hp(x, u, v):
        return B(P + np.array([x, 0, 0]) + u * U + v * Vv)
    arm = rig(horse, hp, (B(g["EAR_BASE"]), B(g["EAR_BASE"] + g["EAR_H"] * g["EAR_L"])))
    obs = eyes(horse, g["EYE_C"], g["EYE_N"], g["EYE_A"], g["EYE_B"])
    hm = hair_material("Horse_Hair")
    fm = hair_material("Horse_Fine_Hair", .55, .3)
    for n, c, m in (("Horse_Mane", "hair_mane.npz", hm), ("Horse_Forelock", "hair_forelock.npz", hm),
                    ("Horse_Tail", "hair_tail.npz", hm), ("Horse_Lashes_Whiskers", "hair_fine.npz", fm)):
        obs.append(hair(n, c, m, horse))
    o = bpy.data.objects["Horse_Web"]
    for c in list(o.users_collection):
        c.objects.unlink(o)
    web.objects.link(o)
    o.data.materials[0] = web_material("Horse_Head_Web", "head")
    o.data.materials[1] = web_material("Horse_Body_Web", "body")
    d = np.load(CACHE + "web_normals.npz")
    set_weights(o, d["W"])
    set_blink(o, d["B"])
    obs.append(o)
    h = bpy.data.objects["Horse_HighPoly"]
    d = np.load(CACHE + "high_rig.npz")
    set_weights(h, d["W"])
    set_blink(h, d["B"])
    obs.append(h)
    for q in obs:
        bind(q, arm)
    for n in ("Draft_Eye_L", "Draft_Eye_R"):
        drop(n)
    animations(arm)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, 240
    sc.frame_set(0)
    return arm, obs
