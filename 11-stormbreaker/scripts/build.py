"""Builds the Stormbreaker scene from scratch. Run inside Blender.

Frame of reference: the head centre is the local origin, the handle runs down -Z,
the axe blade points to -X and the hammer to +X. 0.0025 m equals one pixel of the
prop reference photo.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

FRAMES = 240
FPS = 30
PX = 0.0025
HANDLE_BOTTOM = -1.09
HOVER = 0.045
TILT = math.radians(13)
SPARK_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sparks.npz")


def clear_scene():
    for block in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                  bpy.data.node_groups, bpy.data.lights, bpy.data.cameras, bpy.data.worlds,
                  bpy.data.collections):
        for item in list(block):
            block.remove(item)


def link(obj, parent=None, collection=None):
    (collection or bpy.context.scene.collection).objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


def mesh_object(name, verts, faces, mats, parent=None, face_mats=None, sharp=30, bevel=0.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if face_mats:
        me.polygons.foreach_set("material_index", face_mats)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    ob = link(bpy.data.objects.new(name, me), parent)
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(35)
        mod.harden_normals = False
    return ob


# ---------------------------------------------------------------- materials

class Nodes:
    def __init__(self, tree):
        self.tree = tree
        tree.nodes.clear()

    def __call__(self, kind, links=None, **props):
        node = self.tree.nodes.new(kind)
        for key, value in props.items():
            setattr(node, key, value)
        for key, value in (links or {}).items():
            socket = node.inputs[key]
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, socket)
            else:
                socket.default_value = value
        return node

    def math(self, op, a, b=None, clamp=False):
        links = {0: a}
        if b is not None:
            links[1] = b
        return self("ShaderNodeMath", links, operation=op, use_clamp=clamp).outputs[0]

    def vmath(self, op, a, b=None):
        links = {0: a}
        if b is not None:
            links[1] = b
        return self("ShaderNodeVectorMath", links, operation=op).outputs[0]

    def map(self, value, f0, f1, t0, t1):
        return self("ShaderNodeMapRange", {"Value": value, "From Min": f0, "From Max": f1,
                                           "To Min": t0, "To Max": t1}, clamp=True).outputs[0]

    def mix(self, fac, a, b):
        node = self("ShaderNodeMix", data_type="RGBA")
        for socket, value in ((node.inputs["Factor"], fac), (node.inputs[6], a), (node.inputs[7], b)):
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, socket)
            else:
                socket.default_value = value
        return node.outputs[2]

    def noise(self, vector, scale, detail=4.0, rough=0.55):
        return self("ShaderNodeTexNoise", {"Vector": vector, "Scale": scale, "Detail": detail,
                                           "Roughness": rough}).outputs["Fac"]


def drive(socket_or_id, path, expression, index=-1):
    fc = socket_or_id.driver_add(path) if index < 0 else socket_or_id.driver_add(path, index)
    fc.driver.expression = expression
    return fc


def new_material(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n = Nodes(mat.node_tree)
    out = n("ShaderNodeOutputMaterial")
    return mat, n, out


def metal(name, color_a, color_b, rough, veins=0.0, metallic=1.0, dent=0.25):
    mat, n, out = new_material(name)
    co = n("ShaderNodeTexCoord").outputs["Object"]
    tone = n.map(n.noise(co, 9.0, 6.0, 0.65), 0.35, 0.68, 0.0, 1.0)
    color = n.mix(tone, (*color_a, 1), (*color_b, 1))
    # Forging marks, fine scratches and pitting drive roughness and the normal.
    stretched = n.vmath("MULTIPLY", co, (6.0, 60.0, 60.0))
    scratch = n.noise(stretched, 7.0, 2.0)
    hammer = n("ShaderNodeTexVoronoi", {"Vector": co, "Scale": 55.0}).outputs["Distance"]
    grain = n.noise(co, 260.0, 2.0)
    roughness = n.math("ADD", n.map(tone, 0, 1, rough, rough + 0.12),
                       n.map(scratch, 0.45, 0.75, -0.06, 0.16), clamp=True)
    height = n.math("ADD", n.math("MULTIPLY", hammer, dent),
                    n.math("ADD", n.math("MULTIPLY", scratch, 0.22), n.math("MULTIPLY", grain, 0.12)))
    normal = n("ShaderNodeBump", {"Height": height, "Strength": 0.35, "Distance": 0.006}).outputs[0]
    bsdf = n("ShaderNodeBsdfPrincipled", {"Base Color": color, "Metallic": metallic,
                                          "Roughness": roughness, "Normal": normal})
    if veins:
        # The vein pattern travels on a circle in texture space so that it loops.
        offset = n("ShaderNodeCombineXYZ")
        drive(offset.inputs[0], "default_value", f"0.07*cos(2*pi*(frame-1)/{FRAMES})")
        drive(offset.inputs[2], "default_value", f"0.07*sin(2*pi*(frame-1)/{FRAMES})")
        moving = n.vmath("ADD", co, offset.outputs[0])
        warp = n("ShaderNodeTexNoise", {"Vector": moving, "Scale": 22.0, "Detail": 3.0}).outputs["Color"]
        warped = n.vmath("ADD", moving, n.vmath("MULTIPLY", warp, (0.09, 0.09, 0.09)))
        edge = n("ShaderNodeTexVoronoi", {"Vector": warped, "Scale": 9.0},
                 feature="DISTANCE_TO_EDGE").outputs["Distance"]
        line = n.map(edge, 0.0, 0.028, 1.0, 0.0)
        patch = n.map(n.noise(moving, 7.0, 2.0), 0.5, 0.66, 0.0, 1.0)
        glow = n.math("MULTIPLY", n.math("MULTIPLY", line, patch), veins)
        bsdf.inputs["Emission Color"].default_value = (0.08, 0.32, 1.0, 1)
        n.tree.links.new(glow, bsdf.inputs["Emission Strength"])
    n.tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def emission(name, color, strength):
    mat, n, out = new_material(name)
    em = n("ShaderNodeEmission", {"Color": (*color, 1), "Strength": strength})
    n.tree.links.new(em.outputs[0], out.inputs["Surface"])
    return mat


def fibrous(name, dark, mid, light, stretch, rough, bump):
    mat, n, out = new_material(name)
    co = n("ShaderNodeTexCoord").outputs["Object"]
    long = n.vmath("MULTIPLY", co, (1.0, 1.0, stretch))
    grain = n.noise(long, 75.0, 8.0, 0.68)
    ridge = n("ShaderNodeTexVoronoi", {"Vector": long, "Scale": 95.0},
              feature="DISTANCE_TO_EDGE").outputs["Distance"]
    blotch = n.noise(co, 11.0, 3.0)
    color = n.mix(n.map(grain, 0.38, 0.62, 0, 1), (*dark, 1), (*mid, 1))
    color = n.mix(n.map(blotch, 0.52, 0.72, 0, 0.8), color, (*light, 1))
    color = n.mix(n.map(ridge, 0.0, 0.09, 0.85, 0.0), color, (*dark, 1))
    height = n.math("ADD", grain, n.math("MULTIPLY", n.map(ridge, 0.0, 0.2, 0, 1), 0.7))
    normal = n("ShaderNodeBump", {"Height": height, "Strength": bump, "Distance": 0.006}).outputs[0]
    bsdf = n("ShaderNodeBsdfPrincipled", {"Base Color": color, "Roughness": n.map(grain, 0.3, 0.7, rough + 0.12, rough - 0.08),
                                          "Normal": normal})
    n.tree.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def make_materials():
    return {
        "silver": metal("Uru_Silver", (0.50, 0.52, 0.60), (0.27, 0.28, 0.40), 0.24, veins=5.0),
        "edge": metal("Uru_Edge", (0.80, 0.82, 0.92), (0.55, 0.60, 0.80), 0.10, veins=3.0, dent=0.05),
        "dark": metal("Uru_Dark", (0.16, 0.16, 0.22), (0.07, 0.07, 0.12), 0.33, veins=7.0),
        "blue": metal("Uru_Violet", (0.20, 0.22, 0.62), (0.34, 0.36, 0.72), 0.16, veins=8.0, metallic=0.9, dent=0.1),
        "energy": emission("Energy", (0.07, 0.34, 1.0), 9.0),
        "rune": emission("Rune", (0.12, 0.45, 1.0), 7.0),
        "bolt": emission("Lightning", (0.09, 0.30, 1.0), 11.0),
        "arc": emission("Arc", (0.14, 0.42, 1.0), 14.0),
        "spark": emission("Spark", (0.16, 0.45, 1.0), 13.0),
        "dust": emission("Dust", (0.25, 0.48, 1.0), 0.8),
        "bark": fibrous("Groot_Wood", (0.022, 0.010, 0.004), (0.15, 0.072, 0.028), (0.28, 0.165, 0.075), 0.09, 0.66, 0.9),
        "cord": fibrous("Leather_Cord", (0.028, 0.013, 0.005), (0.18, 0.085, 0.032), (0.32, 0.18, 0.075), 0.55, 0.55, 0.6),
    }


# ---------------------------------------------------------------- head

def catmull(points, samples=400):
    pts = [Vector(p) for p in points]
    pts = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]
    dense = []
    segments = len(pts) - 3
    for i in range(segments):
        p0, p1, p2, p3 = pts[i:i + 4]
        for k in range(samples // segments):
            t = k / (samples // segments)
            dense.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    dense.append(pts[-2])
    lengths = [0.0]
    for a, b in zip(dense, dense[1:]):
        lengths.append(lengths[-1] + (b - a).length)

    def at(s):
        target = min(max(s, 0.0), 1.0) * lengths[-1]
        lo, hi = 0, len(lengths) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if lengths[mid] <= target:
                lo = mid
            else:
                hi = mid
        span = lengths[hi] - lengths[lo] or 1.0
        return dense[lo].lerp(dense[hi], (target - lengths[lo]) / span)
    return at


def px(v, u):
    """Reference-photo coordinates (toward hammer, down the handle) to local XZ."""
    return (v * PX, -u * PX)


INNER = catmull([px(-18, -19), px(-19, 1), px(-18, 22)])
TOP = catmull([px(-18, -19), px(-31, -22), px(-47, -30), px(-60, -43)])
BOTTOM = catmull([px(-18, 22), px(-31, 27), px(-44, 41), px(-53, 63), px(-62, 95)])
OUTER = catmull([px(-60, -43), px(-83, -32), px(-101, -11), px(-108, 15), px(-102, 43), px(-87, 70), px(-62, 95)])


def blade_point(s, t):
    c00, c01, c10, c11 = INNER(0), OUTER(0), INNER(1), OUTER(1)
    return (INNER(s) * (1 - t) + OUTER(s) * t + TOP(t) * (1 - s) + BOTTOM(t) * s
            - (c00 * (1 - s) * (1 - t) + c01 * (1 - s) * t + c10 * s * (1 - t) + c11 * s * t))


# (t from neck to cutting edge, half thickness, material of the band ending here)
PROFILE = [
    (0.00, 0.040, "dark"), (0.17, 0.040, "dark"), (0.19, 0.031, "silver"), (0.30, 0.031, "silver"),
    (0.46, 0.030, "silver"), (0.475, 0.022, "dark"), (0.485, 0.021, "energy"), (0.497, 0.021, "energy"),
    (0.51, 0.027, "dark"), (0.60, 0.0265, "silver"), (0.70, 0.0255, "silver"), (0.725, 0.029, "edge"),
    (0.745, 0.029, "edge"), (0.76, 0.023, "silver"), (0.88, 0.012, "edge"), (0.965, 0.0042, "edge"),
    (1.00, 0.0009, "edge"),
]


def half_thickness(t):
    for (t0, h0, _), (t1, h1, _) in zip(PROFILE, PROFILE[1:]):
        if t0 <= t <= t1:
            return h0 + (h1 - h0) * (t - t0) / (t1 - t0)
    return PROFILE[-1][1]


def build_blade(mats, parent):
    ns = 90
    ts = [p[0] for p in PROFILE]
    nt = len(ts)
    names = ["silver", "edge", "dark", "energy"]
    verts, faces, fm = [], [], []
    for side in (-1, 1):
        for i in range(ns + 1):
            s = i / ns
            for t, h, _ in PROFILE:
                p = blade_point(s, t)
                verts.append((p.x, side * h, p.y))
    layer = (ns + 1) * nt

    def vid(side, i, j):
        return side * layer + i * nt + j

    for side in (0, 1):
        for i in range(ns):
            for j in range(nt - 1):
                faces.append((vid(side, i, j), vid(side, i + 1, j), vid(side, i + 1, j + 1), vid(side, i, j + 1)))
                mat = PROFILE[j + 1][2]
                if mat == "energy" and not 6 < i < ns - 7:
                    mat = "dark"
                fm.append(names.index(mat))
    border = ([(i, 0) for i in range(ns)] + [(ns, j) for j in range(nt - 1)]
              + [(i, nt - 1) for i in range(ns, 0, -1)] + [(0, j) for j in range(nt - 1, 0, -1)])
    for k, (i, j) in enumerate(border):
        a, b = border[(k + 1) % len(border)]
        faces.append((vid(0, i, j), vid(0, a, b), vid(1, a, b), vid(1, i, j)))
        fm.append(names.index("edge" if j == nt - 1 else "dark"))
    mesh_object("Blade", verts, faces, [mats[n] for n in names], parent, fm, sharp=22, bevel=0.0012)

    # Raised rims that frame the upper and lower flanks of the blade.
    for label, s in (("Blade_Rim_Top", 0.035), ("Blade_Rim_Bottom", 0.965)):
        for side in (-1, 1):
            pts = [blade_point(s, 0.05 + 0.83 * k / 24) for k in range(25)]
            path = [Vector((p.x, side * (half_thickness(0.05 + 0.83 * k / 24) + 0.001), p.y))
                    for k, p in enumerate(pts)]
            tube(label, path, [0.0045 - 0.0025 * k / 24 for k in range(25)], mats["edge"], parent, sides=6, sharp=25)

    # Energy running along the cutting edge.
    path = []
    for k in range(91):
        p = blade_point(0.02 + 0.96 * k / 90, 1.0)
        path.append(Vector((p.x - 0.0008, 0, p.y)))
    tube("Edge_Glow", path, [0.0016 * math.sin(math.pi * (0.04 + 0.92 * k / 90)) ** 0.4 for k in range(91)],
         mats["energy"], parent, sides=6)


RUNES = [
    [((0, 0), (0, 1)), ((0, 1), (1, .72)), ((0, .68), (1, .40))],
    [((0, 0), (0, 1)), ((0, 1), (1, .5)), ((1, .5), (0, 0))],
    [((.5, 0), (.5, 1)), ((.5, .65), (0, 1)), ((.5, .65), (1, 1))],
    [((0, 0), (0, 1)), ((0, 1), (1, .7)), ((1, .7), (0, .45)), ((0, .45), (1, 0))],
    [((.5, 0), (.5, 1)), ((0, .72), (.5, 1)), ((1, .72), (.5, 1))],
    [((0, 0), (1, .5)), ((1, .5), (0, 1))],
    [((0, 0), (0, 1)), ((1, 0), (1, 1)), ((0, .7), (1, .35))],
    [((.5, 0), (1, .5)), ((1, .5), (.5, 1)), ((.5, 1), (0, .5)), ((0, .5), (.5, 0))],
]


def build_runes(mats, parent):
    rng = random.Random(11)
    for side in (-1, 1):
        for k in range(9):
            s = 0.14 + 0.72 * k / 8
            t = 0.605
            centre = blade_point(s, t)
            up = (blade_point(s, t + 0.02) - centre).normalized()
            along = (blade_point(s + 0.01, t) - centre).normalized()
            width, height = 0.0105, 0.020
            for a, b in rng.choice(RUNES):
                path = []
                for step in range(7):
                    q = Vector(a).lerp(Vector(b), step / 6)
                    p2 = centre + along * (q.x - 0.5) * width + up * (q.y - 0.5) * height
                    offset = (q.y - 0.5) * height / max((blade_point(s, 1) - blade_point(s, 0)).length, 1e-4)
                    path.append(Vector((p2.x, side * (half_thickness(t + offset) + 0.0002), p2.y)))
                tube("Rune", path, [0.0011] * len(path), mats["rune"], parent, sides=5)


def octagon(x, half_z, half_y, z_centre, chamfer=0.3):
    c = min(half_z, half_y) * chamfer
    ring = [(-half_y, -half_z + c), (-half_y, half_z - c), (-half_y + c, half_z), (half_y - c, half_z),
            (half_y, half_z - c), (half_y, -half_z + c), (half_y - c, -half_z), (-half_y + c, -half_z)]
    return [(x, y, z + z_centre) for y, z in ring]


def loft(name, sections, mats, parent, band_mats, cap_mats=(0, 0), bevel=0.002):
    verts, faces, fm = [], [], []
    for v, hz, hy, zc in sections:
        verts += octagon(v * PX, hz, hy, zc)
    for i in range(len(sections) - 1):
        for k in range(8):
            faces.append((i * 8 + k, i * 8 + (k + 1) % 8, (i + 1) * 8 + (k + 1) % 8, (i + 1) * 8 + k))
            fm.append(band_mats[i])
    faces.append(tuple(range(7, -1, -1)))
    fm.append(cap_mats[0])
    last = (len(sections) - 1) * 8
    faces.append(tuple(range(last, last + 8)))
    fm.append(cap_mats[1])
    return mesh_object(name, verts, faces, mats, parent, fm, sharp=25, bevel=bevel)


def inset_panels(obj, pick, thickness, depth, material_index, rim_index):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    chosen = [f for f in bm.faces if pick(f)]
    for face in chosen:
        ring = bmesh.ops.inset_individual(bm, faces=[face], thickness=thickness, depth=0.0)["faces"]
        for f in ring:
            f.material_index = rim_index
        ring2 = bmesh.ops.inset_individual(bm, faces=[face], thickness=depth * 0.8, depth=-depth)["faces"]
        for f in ring2:
            f.material_index = rim_index
        face.material_index = material_index
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.set_sharp_from_angle(angle=math.radians(25))


def build_hammer(mats, parent):
    names = ["silver", "edge", "dark", "blue", "energy"]
    m = [mats[n] for n in names]
    sections = [
        (20, .040, .040, 0), (31, .040, .040, 0), (32, .034, .034, 0), (35, .034, .034, 0),
        (37, .058, .055, 0), (45, .058, .055, 0), (47, .046, .046, -.002),
        (93, .074, .064, -.015), (95, .083, .072, -.016), (105, .083, .072, -.017),
        (107, .074, .064, -.017), (113, .062, .054, -.018),
    ]
    bands = [0, 2, 2, 0, 1, 0, 3, 2, 1, 2, 1]
    head = loft("Hammer", sections, m, parent, bands, cap_mats=(2, 1))
    x0, x1 = 47 * PX, 93 * PX

    def side_faces(f):
        c = f.calc_center_median()
        return x0 < c.x < x1 and max(abs(f.normal.y), abs(f.normal.z)) > 0.85

    inset_panels(head, side_faces, 0.009, 0.006, 3, 1)
    inset_panels(head, lambda f: f.normal.x > 0.9, 0.012, 0.006, 3, 1)
    inset_panels(head, lambda f: f.normal.x > 0.9 and abs(f.calc_center_median().x - (113 * PX - .006)) < .002,
                 0.014, 0.005, 2, 0)

    # Glowing seams down the middle of each hammer panel.
    for side in (-1, 1):
        for axis in ("y", "z"):
            path, rad = [], []
            for k in range(20):
                f = k / 19
                v = 52 + 36 * f
                hz = .046 + (.074 - .046) * (v - 47) / 46
                hy = .046 + (.064 - .046) * (v - 47) / 46
                zc = -.002 + (-.013) * (v - 47) / 46
                if axis == "y":
                    path.append(Vector((v * PX, side * (hy - .0052), zc)))
                else:
                    path.append(Vector((v * PX, 0, zc + side * (hz - .0052))))
                rad.append(0.0022 * math.sin(math.pi * (0.05 + 0.9 * f)) ** 0.5)
            tube("Hammer_Seam", path, rad, mats["energy"], parent, sides=6)


def box(name, centre, size, mat, parent, bevel=0.0018):
    cx, cy, cz = centre
    sx, sy, sz = (s / 2 for s in size)
    verts = [(cx + i * sx, cy + j * sy, cz + k * sz) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_object(name, verts, faces, [mat], parent, bevel=bevel)


def build_core(mats, parent):
    names = ["silver", "edge", "dark"]
    m = [mats[n] for n in names]
    sections = [(-25, .048, .046, 0), (-21, .058, .052, 0), (-14, .058, .052, 0), (-12, .050, .045, 0),
                (13, .050, .045, 0), (15, .058, .052, 0), (21, .058, .052, 0), (24, .044, .044, 0)]
    loft("Core", sections, m, parent, [1, 0, 2, 0, 2, 0, 1])

    # Spine running from the blade root into the hammer with a lit channel.
    for side in (-1, 1):
        for z in (-0.019, 0.019):
            box("Spine_Rail", (-0.004, side * 0.0535, z), (0.208, 0.009, 0.010), mats["edge"], parent)
        box("Spine_Channel", (-0.004, side * 0.0505, 0), (0.196, 0.006, 0.024), mats["dark"], parent)
        box("Spine_Light", (-0.004, side * 0.0540, 0), (0.182, 0.002, 0.0065), mats["energy"], parent, bevel=0.0008)
        for x in (-0.088, -0.070, 0.066, 0.084):
            box("Spine_Clamp", (x, side * 0.056, 0), (0.008, 0.008, 0.054), mats["silver"], parent)
    for z, sx in ((0.064, 0.085), (-0.064, 0.085)):
        box("Core_Cap", (0, 0, z), (sx, 0.062, 0.012), mats["silver"], parent, bevel=0.004)


# ---------------------------------------------------------------- handle

def tube(name, path, radii, mat, parent=None, sides=10, sharp=60, lumpy=0.0, seed=0):
    verts, faces = [], []
    n = len(path)
    normal = None
    for i, p in enumerate(path):
        tangent = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        if normal is None:
            ref = Vector((1, 0, 0)) if abs(tangent.x) < 0.9 else Vector((0, 1, 0))
            normal = tangent.cross(ref).normalized()
        normal = (normal - tangent * normal.dot(tangent)).normalized()
        binormal = tangent.cross(normal)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            d = normal * math.cos(a) + binormal * math.sin(a)
            r = radii[i]
            if lumpy:
                q = Vector((math.cos(a) * 3.0 + seed * 7.1, math.sin(a) * 3.0, i * 0.11))
                r *= 1 + lumpy * noise.noise(q) + lumpy * 0.5 * noise.noise(q * 3.1)
            verts.append(p + d * r)
    for i in range(n - 1):
        for k in range(sides):
            faces.append((i * sides + k, i * sides + (k + 1) % sides,
                          (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k))
    faces.append(tuple(range(sides - 1, -1, -1)))
    faces.append(tuple(range((n - 1) * sides, n * sides)))
    return mesh_object(name, verts, faces, [mat], parent, sharp=sharp)


def centre_line(z):
    away = min(1.0, max(0.0, -z / 0.3))
    return Vector((away * (0.016 * math.sin(-z * 4.3 - 0.9) + 0.006 * math.sin(-z * 13.0)),
                   away * 0.006 * math.sin(-z * 7.0), z))


def handle_radius(z):
    flare = max(0.0, (-z - 0.96) / 0.13)
    return 0.0255 + 0.009 * flare ** 1.6 + 0.0015 * math.sin(-z * 17.0)


def join(objects, name):
    verts, faces = [], []
    for ob in objects:
        base = len(verts)
        verts += [v.co.copy() for v in ob.data.vertices]
        faces += [[base + i for i in p.vertices] for p in ob.data.polygons]
    mat, parent = objects[0].data.materials[0], objects[0].parent
    for ob in objects:
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    return mesh_object(name, verts, faces, [mat], parent, sharp=55)


def build_handle(mats, parent):
    steps = 260
    zs = [0.03 + (HANDLE_BOTTOM - 0.03) * i / steps for i in range(steps + 1)]
    wood = [tube("Wood_Core", [centre_line(z) for z in zs], [handle_radius(z) * 0.72 for z in zs],
                 mats["bark"], parent, sides=16, lumpy=0.12, seed=1)]
    for strand in range(5):
        path, radii = [], []
        for z in zs:
            a = 2 * math.pi * (strand / 5 + 0.85 * -z) + 0.35 * math.sin(-z * 9 + strand * 2.1)
            r = handle_radius(z) * 0.62
            path.append(centre_line(z) + Vector((math.cos(a) * r, math.sin(a) * r, 0)))
            radii.append(handle_radius(z) * (0.42 + 0.07 * math.sin(-z * 21 + strand * 1.7)))
        wood.append(tube(f"Wood_Strand_{strand}", path, radii, mats["bark"], parent, sides=9,
                         lumpy=0.22, seed=strand + 2))
    handle = join(wood, "Handle")

    def root(name, points, r0, r1, seed):
        curve = catmull([tuple(p) for p in points], 120)
        path = [curve(i / 80) for i in range(81)]
        radii = [r0 + (r1 - r0) * i / 80 for i in range(81)]
        return tube(name, path, radii, mats["bark"], parent, sides=10, lumpy=0.2, seed=seed)

    # Roots that split from the shaft, cradle the head and twine together above it.
    roots = []
    for k, side in enumerate((-1, 1)):
        roots.append(root("Root_Cradle", [(0.004 * side, side * 0.012, -0.19), (-0.020 * side, side * 0.040, -0.11),
                                          (-0.034 * side, side * 0.062, -0.035), (0.002, side * 0.068, 0.028),
                                          (0.030 * side, side * 0.050, 0.070), (0.008 * side, side * 0.012, 0.100),
                                          (-0.018 * side, -side * 0.022, 0.112), (-0.030 * side, -side * 0.040, 0.090)],
                          0.017, 0.006, 20 + k))
        roots.append(root("Root_Side", [(side * 0.010, 0.0, -0.21), (side * 0.038, side * 0.022, -0.10),
                                        (side * 0.034, side * 0.056, -0.022), (side * 0.006, side * 0.064, 0.050),
                                        (-side * 0.026, side * 0.040, 0.083), (-side * 0.042, 0.0, 0.082)],
                          0.012, 0.004, 30 + k))
    join(roots, "Roots")

    # Criss-crossed lashing around the neck of the head.
    lashing = []
    rng = random.Random(5)
    for k in range(12):
        x0 = -0.039 + 0.0071 * k
        slant = (0.022 if k % 2 else -0.022)
        path = []
        for i in range(73):
            a = 2 * math.pi * i / 72
            wob = 1 + 0.02 * math.sin(3 * a + k)
            path.append(Vector((x0 + slant * math.sin(a + k * 0.35), 0.0615 * math.cos(a) * wob,
                                0.0700 * math.sin(a) * wob)))
        lashing.append(tube("Lash", path, [0.0056 + rng.random() * 0.0013] * 73, mats["cord"], parent,
                            sides=8, lumpy=0.12, seed=k))

    def coil(z_top, z_bottom, pitch, thick, seed):
        turns = (z_top - z_bottom) / pitch
        count = int(turns * 24)
        path = []
        for i in range(count + 1):
            z = z_top + (z_bottom - z_top) * i / count
            a = 2 * math.pi * turns * i / count
            r = handle_radius(z) * 1.07
            path.append(centre_line(z) + Vector((math.cos(a) * r, math.sin(a) * r, 0)))
        return tube("Coil", path, [thick] * len(path), mats["cord"], parent, sides=7, lumpy=0.1, seed=seed)

    lashing.append(coil(-0.175, -0.285, 0.0105, 0.0052, 40))
    lashing.append(coil(-0.82, -1.035, 0.0100, 0.0050, 41))
    lashing.append(coil(-0.47, -0.505, 0.0100, 0.0042, 42))
    cord = join(lashing, "Cord_Wraps")

    # Long thin vine that spirals down the whole grip.
    path = []
    for i in range(521):
        z = -0.27 - 0.56 * i / 520
        a = -2 * math.pi * 3.2 * i / 520
        r = handle_radius(z) * 1.04
        path.append(centre_line(z) + Vector((math.cos(a) * r, math.sin(a) * r, 0)))
    tube("Vine", path, [0.0038] * len(path), mats["cord"], parent, sides=6, lumpy=0.25, seed=50)

    cap_z = HANDLE_BOTTOM
    tube("Pommel", [centre_line(cap_z + 0.012), centre_line(cap_z), centre_line(cap_z - 0.018)],
         [0.040, 0.043, 0.030], mats["bark"], parent, sides=14, sharp=35, lumpy=0.12, seed=60)
    return handle, cord


# ---------------------------------------------------------------- geometry nodes

def node_group(name):
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = Nodes(tree)
    return tree, n, n("NodeGroupInput").outputs[0], n("NodeGroupOutput")


def add_modifier(obj, tree):
    mod = obj.modifiers.new(tree.name, "NODES")
    mod.node_group = tree


def splinter_prototype(name, length, radius, mat):
    verts = [(radius, 0, 0), (-radius * .5, radius * .87, 0), (-radius * .5, -radius * .87, 0),
             (0, 0, length / 2), (0, 0, -length / 2)]
    faces = [(0, 1, 3), (1, 2, 3), (2, 0, 3), (1, 0, 4), (2, 1, 4), (0, 2, 4)]
    ob = mesh_object(name, verts, faces, [mat])
    ob.hide_render = True
    ob.hide_viewport = True
    return ob


def random_float(n, low, high):
    node = n("FunctionNodeRandomValue", data_type="FLOAT")
    next(s for s in node.inputs if s.type == "VALUE" and s.name == "Min" and s.enabled).default_value = low
    next(s for s in node.inputs if s.type == "VALUE" and s.name == "Max" and s.enabled).default_value = high
    return next(s for s in node.outputs if s.enabled)


def scatter(target, prototype, density, seed, tilt, smin, smax):
    """Instances `prototype` over the surface of `target`, keeping the base mesh."""
    tree, n, geo, out = node_group(f"Scatter_{prototype.name}")
    dist = n("GeometryNodeDistributePointsOnFaces", {"Mesh": geo, "Density": density, "Seed": seed})
    info = n("GeometryNodeObjectInfo", {"Object": prototype})
    rot = n("FunctionNodeRandomValue", data_type="FLOAT_VECTOR")
    rot.inputs["Min"].default_value = (-tilt, -tilt, 0)
    rot.inputs["Max"].default_value = (tilt, tilt, 6.28)
    scale = random_float(n, smin, smax)
    euler = n("FunctionNodeEulerToRotation", {"Euler": rot.outputs["Value"]})
    inst = n("GeometryNodeInstanceOnPoints", {"Points": dist.outputs["Points"],
                                              "Instance": info.outputs["Geometry"],
                                              "Rotation": euler.outputs["Rotation"],
                                              "Scale": scale})
    joined = n("GeometryNodeJoinGeometry")
    tree.links.new(geo, joined.inputs[0])
    tree.links.new(inst.outputs[0], joined.inputs[0])
    tree.links.new(joined.outputs[0], out.inputs[0])
    add_modifier(target, tree)


def frame_filter(n, geo, step):
    """Deletes points whose integer attribute "f" is not the current time step."""
    time = n("GeometryNodeInputSceneTime").outputs["Frame"]
    current = n.math("FLOOR", n.math("DIVIDE", n.math("SUBTRACT", time, 1.0), float(step)))
    current = n.math("MODULO", current, float(FRAMES // step))
    attr = n("GeometryNodeInputNamedAttribute", {"Name": "f"}, data_type="INT").outputs["Attribute"]
    compare = n("FunctionNodeCompare", data_type="FLOAT", operation="NOT_EQUAL")
    n.tree.links.new(attr, compare.inputs[0])
    n.tree.links.new(current, compare.inputs[1])
    compare.inputs["Epsilon"].default_value = 0.5
    return n("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": compare.outputs[0]},
             domain="POINT").outputs[0]


# ---------------------------------------------------------------- lightning

def jagged(a, b, rng, spread, depth):
    pts = [a, b]
    for _ in range(depth):
        nxt = [pts[0]]
        for p, q in zip(pts, pts[1:]):
            d = q - p
            off = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
            off -= d.normalized() * off.dot(d.normalized())
            nxt += [(p + q) / 2 + off * d.length * spread, q]
        pts = nxt
    return pts


def add_bolt(buf, path, radius, step, sides=4):
    verts, faces, ids = buf
    n = len(path)
    base = len(verts)
    for i, p in enumerate(path):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        u = t.orthogonal().normalized()
        w = t.cross(u)
        r = radius * (1 - 0.8 * i / (n - 1))
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(p + (u * math.cos(a) + w * math.sin(a)) * r)
            ids.append(step)
    for i in range(n - 1):
        for k in range(sides):
            faces.append((base + i * sides + k, base + i * sides + (k + 1) % sides,
                          base + (i + 1) * sides + (k + 1) % sides, base + (i + 1) * sides + k))


def filtered_object(name, buf, mat, step, parent=None):
    verts, faces, ids = buf
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.attributes.new("f", "INT", "POINT").data.foreach_set("value", ids)
    ob = link(bpy.data.objects.new(name, me), parent)
    tree, n, geo, out = node_group(f"Filter_{name}")
    tree.links.new(frame_filter(n, geo, step), out.inputs[0])
    add_modifier(ob, tree)
    return ob


def head_surface_points():
    pts = []
    for i in range(12):
        for j in range(7):
            s, t = i / 11, j / 6
            p = blade_point(s, t)
            for side in (-1, 1):
                pts.append(Vector((p.x, side * (half_thickness(t) + 0.006), p.y)))
    for v in range(-20, 114, 8):
        hz = 0.05 if v < 47 else 0.05 + 0.033 * (v - 47) / 66
        for y, z in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, -.7), (-.7, .7), (.7, -.7)):
            pts.append(Vector((v * PX, y * (hz + 0.004), z * (hz + 0.006))))
    return pts


def build_lightning(mats, spin_parent, weapon_parent, head_world):
    surface = head_surface_points()
    arcs = ([], [], [])
    step = 2
    for s in range(FRAMES // step):
        rng = random.Random(1000 + s)
        for _ in range(7):
            a = rng.choice(surface)
            near = [p for p in surface if 0.05 < (p - a).length < 0.17 and p.y * a.y >= 0]
            if not near:
                continue
            path = jagged(a, rng.choice(near), rng, 0.20, 5)
            add_bolt(arcs, path, rng.uniform(0.0008, 0.0019), s)
            if rng.random() < 0.4:
                start = path[rng.randrange(6, 26)]
                end = start + Vector((rng.uniform(-.08, .08), rng.uniform(-.08, .08), rng.uniform(-.08, .08)))
                add_bolt(arcs, jagged(start, end, rng, 0.22, 4), 0.0008, s)
        # Occasional arc crawling down the handle.
        if rng.random() < 0.55:
            z = rng.uniform(-0.75, -0.15)
            ang = rng.uniform(0, 6.28)
            a = centre_line(z) + Vector((0.035 * math.cos(ang), 0.035 * math.sin(ang), 0))
            z2 = z - rng.uniform(0.09, 0.22)
            b = centre_line(z2) + Vector((0.035 * math.cos(ang + 2), 0.035 * math.sin(ang + 2), 0))
            add_bolt(arcs, jagged(a, b, rng, 0.17, 5), 0.0011, s)
    filtered_object("Head_Arcs", arcs, mats["arc"], step, weapon_parent)

    # Large bolts stay in world space and lash out from the head into the frame.
    big = ([], [], [])
    ends = [Vector((-1.55, 0.35, 0.95)), Vector((1.6, 0.55, 1.75)), Vector((1.25, 0.2, 0.62)),
            Vector((-1.1, 0.6, 1.80))]
    for s in range(FRAMES // step):
        for k, end in enumerate(ends):
            # Each bolt holds for three steps (with shimmer) and then rests, on a staggered rhythm.
            group = (s + k * 4) // 3
            if (group + k) % 4 > 1:
                continue
            rng = random.Random(5000 + group * 11 + k)
            shimmer = random.Random(9000 + s * 11 + k)
            start = head_world + Vector((0.05 if end.x > 0 else -0.08, 0.06, 0.02))
            target = end + Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), rng.uniform(-.25, .25)))
            path = jagged(start, target, rng, 0.17, 6)
            path = [p + Vector((shimmer.gauss(0, 1), shimmer.gauss(0, 1), shimmer.gauss(0, 1))) * 0.0045 for p in path]
            path[0] = start
            add_bolt(big, path, 0.0034, s, sides=5)
            for _ in range(3):
                a = path[rng.randrange(10, 54)]
                b = a + Vector((rng.uniform(.05, .3) * (1 if end.x > 0 else -1), rng.uniform(-.15, .15),
                                rng.uniform(-.3, .3)))
                add_bolt(big, jagged(a, b, rng, 0.2, 4), 0.0014, s)
    filtered_object("Sky_Bolts", big, mats["bolt"], step)


# ---------------------------------------------------------------- stage

def build_world():
    world = bpy.data.worlds.new("Storm_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    n = Nodes(world.node_tree)
    out = n("ShaderNodeOutputWorld")
    direction = n("ShaderNodeTexCoord").outputs["Generated"]
    z = n("ShaderNodeSeparateXYZ", {0: direction}).outputs["Z"]
    ramp = n("ShaderNodeValToRGB", {"Fac": n.map(z, -0.25, 0.35, 0, 1)})
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.0016, 0.0040, 0.020, 1)
    els[1].position, els[1].color = 1.0, (0.0004, 0.0009, 0.008, 1)
    for pos, col in ((0.38, (0.006, 0.030, 0.150, 1)), (0.55, (0.004, 0.020, 0.105, 1))):
        els.new(pos).color = col
    clouds = n.map(n.noise(n.vmath("MULTIPLY", direction, (1, 1, 2.6)), 3.2, 7.0, 0.62), 0.42, 0.72, 0.55, 1.9)
    color = n.vmath("MULTIPLY", ramp.outputs["Color"], clouds)
    background = n("ShaderNodeBackground", {"Color": color, "Strength": 1.0})
    world.node_tree.links.new(background.outputs[0], out.inputs["Surface"])


def build_floor():
    mat, n, out = new_material("Polished_Floor")
    pos = n("ShaderNodeNewGeometry").outputs["Position"]
    radial = n("ShaderNodeVectorMath", {0: n.vmath("MULTIPLY", pos, (1, 1, 0))}, operation="LENGTH").outputs["Value"]
    smudge = n.noise(pos, 2.4, 6.0, 0.65)
    ripple = n("ShaderNodeBump", {"Height": n.noise(pos, 6.0, 3.0), "Strength": 0.06, "Distance": 0.01}).outputs[0]
    bsdf = n("ShaderNodeBsdfPrincipled", {"Base Color": (0.20, 0.27, 0.46, 1), "Metallic": 1.0,
                                          "Roughness": n.map(smudge, 0.42, 0.72, 0.015, 0.11),
                                          "Normal": ripple})
    # A faint pool of storm light under the weapon gives the mirror a readable surface.
    pool = n.math("POWER", n.map(radial, 0.05, 1.25, 1.0, 0.0), 2.2)
    veil = n.map(n.noise(pos, 5.0, 8.0, 0.7), 0.42, 0.70, 0.15, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.02, 0.12, 0.65, 1)
    mat.node_tree.links.new(n.math("MULTIPLY", n.math("MULTIPLY", pool, veil), 0.10),
                            bsdf.inputs["Emission Strength"])
    fade = n.map(radial, 1.3, 3.8, 0.0, 1.0)
    clear = n("ShaderNodeBsdfTransparent")
    mixed = n("ShaderNodeMixShader", {0: fade, 1: bsdf.outputs[0], 2: clear.outputs[0]})
    mat.node_tree.links.new(mixed.outputs[0], out.inputs["Surface"])
    r = 4.0
    return mesh_object("Floor", [(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [(0, 1, 2, 3)], [mat])


def build_volumes(head_world):
    mat, n, out = new_material("Haze")
    scatter_node = n("ShaderNodeVolumeScatter", {"Color": (0.30, 0.50, 1.0, 1), "Density": 0.055, "Anisotropy": 0.45})
    mat.node_tree.links.new(scatter_node.outputs[0], out.inputs["Volume"])
    box("Haze_Volume", (0, 0.3, 1.25), (5.0, 3.4, 2.7), mat, None, bevel=0)

    mat, n, out = new_material("Aura")
    co = n("ShaderNodeTexCoord").outputs["Object"]
    length = n("ShaderNodeVectorMath", {0: co}, operation="LENGTH").outputs["Value"]
    offset = n("ShaderNodeCombineXYZ")
    drive(offset.inputs[0], "default_value", f"0.6*cos(2*pi*(frame-1)/{FRAMES})*3")
    drive(offset.inputs[2], "default_value", f"0.6*sin(2*pi*(frame-1)/{FRAMES})*3")
    wisps = n.map(n.noise(n.vmath("ADD", co, offset.outputs[0]), 4.2, 3.0, 0.6), 0.47, 0.70, 0.0, 1.0)
    falloff = n.math("POWER", n.map(length, 0.25, 1.0, 1.0, 0.0), 2.0)
    strength = n.math("MULTIPLY", n.math("MULTIPLY", wisps, falloff), 1.5)
    em = n("ShaderNodeEmission", {"Color": (0.04, 0.24, 1.0, 1), "Strength": strength})
    mat.node_tree.links.new(em.outputs[0], out.inputs["Volume"])
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    me = bpy.data.meshes.new("Aura_Volume")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    aura = link(bpy.data.objects.new("Aura_Volume", me))
    aura.location = head_world
    aura.scale = (0.46, 0.24, 0.27)
    aura.visible_shadow = False


def build_sparks(mats):
    """Loads the GPU-simulated cache written by sparks.py."""
    if not os.path.exists(SPARK_CACHE):
        print("No spark cache at", SPARK_CACHE)
        return
    data = np.load(SPARK_CACHE)
    me = bpy.data.meshes.new("Sparks")
    me.from_pydata(data["position"].tolist(), [], [])
    me.attributes.new("f", "INT", "POINT").data.foreach_set("value", data["frame"])
    me.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", data["size"])
    me.attributes.new("velocity", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", data["velocity"].ravel())
    ob = link(bpy.data.objects.new("Sparks", me))
    proto = splinter_prototype("Spark_Streak", 0.022, 0.0012, mats["spark"])
    tree, n, geo, out = node_group("Spark_Instances")
    points = n("GeometryNodeMeshToPoints", {"Mesh": frame_filter(n, geo, 1)}).outputs[0]
    velocity = n("GeometryNodeInputNamedAttribute", {"Name": "velocity"}, data_type="FLOAT_VECTOR").outputs["Attribute"]
    size = n("GeometryNodeInputNamedAttribute", {"Name": "size"}, data_type="FLOAT").outputs["Attribute"]
    speed = n("ShaderNodeVectorMath", {0: velocity}, operation="LENGTH").outputs["Value"]
    scale = n("ShaderNodeCombineXYZ", {0: size, 1: size,
                                        2: n.math("MULTIPLY", size, n.map(speed, 0.0, 1.2, 0.5, 2.4))}).outputs[0]
    rotation = n("FunctionNodeAlignRotationToVector", {"Vector": velocity}, axis="Z").outputs[0]
    info = n("GeometryNodeObjectInfo", {"Object": proto})
    inst = n("GeometryNodeInstanceOnPoints", {"Points": points, "Instance": info.outputs["Geometry"],
                                              "Rotation": rotation, "Scale": scale})
    tree.links.new(inst.outputs[0], out.inputs[0])
    add_modifier(ob, tree)


def build_dust(mats):
    proto = splinter_prototype("Dust_Mote", 0.0024, 0.0012, mats["dust"])
    rng = random.Random(3)
    pts = [(rng.uniform(-2.0, 2.0), rng.uniform(-0.8, 1.6), rng.uniform(0.05, 1.9)) for _ in range(900)]
    me = bpy.data.meshes.new("Dust")
    me.from_pydata(pts, [], [])
    ob = link(bpy.data.objects.new("Dust", me))
    tree, n, geo, out = node_group("Dust_Drift")
    time = n("GeometryNodeInputSceneTime").outputs["Frame"]
    phase = n.math("MULTIPLY", n.math("SUBTRACT", time, 1.0), 2 * math.pi / FRAMES)
    index = n("GeometryNodeInputIndex").outputs[0]
    angle = n.math("ADD", phase, n.math("MULTIPLY", index, 2.399))
    offset = n("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", n.math("COSINE", angle), 0.035),
                                        2: n.math("MULTIPLY", n.math("SINE", angle), 0.05)}).outputs[0]
    moved = n("GeometryNodeSetPosition", {"Geometry": geo, "Offset": offset}).outputs[0]
    points = n("GeometryNodeMeshToPoints", {"Mesh": moved}).outputs[0]
    info = n("GeometryNodeObjectInfo", {"Object": proto})
    size = random_float(n, 0.25, 1.2)
    inst = n("GeometryNodeInstanceOnPoints", {"Points": points, "Instance": info.outputs["Geometry"],
                                              "Scale": size})
    tree.links.new(inst.outputs[0], out.inputs[0])
    add_modifier(ob, tree)


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, target, energy, color, size, size_y=None, volume=1.0):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color, data.size = energy, color, size
    if size_y:
        data.shape, data.size_y = "RECTANGLE", size_y
    ob = link(bpy.data.objects.new(name, data))
    ob.location = location
    aim(ob, target)
    ob.visible_camera = False
    ob.visible_volume_scatter = volume > 0
    data.volume_factor = volume
    return ob


def exclude_from(light, group):
    light.light_linking.receiver_collection = group
    light.light_linking.blocker_collection = None


def build_lights(head_world, floor):
    not_floor = bpy.data.collections.new("Floor_Excluded")
    not_floor.objects.link(floor)
    not_floor.collection_objects[0].light_linking.link_state = "EXCLUDE"
    mid = (0, 0, 0.8)
    area_light("Key", (-2.0, -2.2, 2.6), mid, 55, (1.0, 0.86, 0.70), 1.1, volume=0.1)
    area_light("Fill", (2.4, -1.8, 1.0), mid, 14, (0.55, 0.68, 1.0), 1.4, volume=0.0)
    area_light("Rim_Blue", (1.7, 1.3, 1.9), mid, 55, (0.08, 0.30, 1.0), 0.5, 1.2, volume=0.12)
    area_light("Rim_Violet", (-1.8, 1.0, 1.0), mid, 40, (0.34, 0.16, 1.0), 0.4, 1.4, volume=0.0)
    area_light("Strip_Front", (-0.9, -2.6, 1.0), mid, 10, (0.85, 0.9, 1.0), 0.12, 2.2, volume=0.0)
    area_light("Top", (0.2, -0.3, 3.0), head_world, 18, (0.7, 0.8, 1.0), 0.6, volume=0.1)

    for ob in bpy.context.scene.collection.objects:
        if ob.type == "LIGHT":
            exclude_from(ob, not_floor)

    spot = bpy.data.lights.new("Shaft", "SPOT")
    spot.energy, spot.color = 2200, (0.12, 0.38, 1.0)
    spot.spot_size, spot.spot_blend, spot.shadow_soft_size = math.radians(24), 0.45, 0.02
    spot.volume_factor = 3.0
    ob = link(bpy.data.objects.new("Shaft", spot))
    ob.location = (0.75, 1.55, 2.75)
    aim(ob, (-0.05, 0, 0.95))
    exclude_from(ob, not_floor)
    second = spot.copy()
    second.energy, second.spot_size = 1600, math.radians(15)
    ob = link(bpy.data.objects.new("Shaft_Left", second))
    ob.location = (-1.35, 1.5, 2.7)
    aim(ob, (0.12, 0, 0.8))
    exclude_from(ob, not_floor)

    for side in (-1, 1):
        lamp = bpy.data.lights.new("Storm_Glow", "POINT")
        lamp.color, lamp.shadow_soft_size = (0.10, 0.36, 1.0), 0.07
        ob = link(bpy.data.objects.new("Storm_Glow", lamp))
        ob.location = head_world + Vector((side * 0.09, -0.17, 0.05))
        # Two incommensurate-looking flickers that still repeat every FRAMES.
        drive(lamp, "energy", f"1.5+0.7*sin(2*pi*(frame-1)*23/{FRAMES}+{side})+0.45*sin(2*pi*(frame-1)*57/{FRAMES})")


def build_camera():
    cam = bpy.data.cameras.new("Camera")
    cam.lens, cam.sensor_width = 58.5, 36
    ob = link(bpy.data.objects.new("Camera", cam))
    ob.location = (0, -5.05, 1.05)
    aim(ob, (0, 0, 0.52))
    cam.dof.use_dof = True
    cam.dof.focus_distance = (Vector((0, 0, 0.95)) - ob.location).length
    cam.dof.aperture_fstop = 2.8
    bpy.context.scene.camera = ob


def build_compositor():
    scene = bpy.context.scene
    tree = bpy.data.node_groups.new("Storm_Grade", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n = Nodes(tree)
    layers = n("CompositorNodeRLayers")

    def bloom(image, threshold, size, strength):
        node = n("CompositorNodeGlare", {"Image": image})
        node.inputs["Type"].default_value = "Bloom"
        node.inputs["Quality"].default_value = "High"
        node.inputs["Threshold"].default_value = threshold
        node.inputs["Size"].default_value = size
        node.inputs["Strength"].default_value = strength
        return node.outputs["Image"]

    image = bloom(layers.outputs["Image"], 1.8, 0.55, 0.6)
    lens = n("CompositorNodeLensdist", {"Image": image})
    lens.inputs["Dispersion"].default_value = 0.006
    lens.inputs["Fit"].default_value = True

    mask = n("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.98, 0.98)
    soft = n("CompositorNodeBlur", {"Image": mask.outputs["Mask"]})
    soft.inputs["Size"].default_value = (350.0, 350.0)
    soft.inputs["Extend Bounds"].default_value = False
    fitted = n("CompositorNodeScale", {"Image": soft.outputs["Image"]})
    fitted.inputs["Type"].default_value = "Render Size"
    shade = n.map(fitted.outputs["Image"], 0.0, 1.0, 0.42, 1.0)
    vignette = n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    vignette.inputs["Factor"].default_value = 1.0
    tree.links.new(lens.outputs["Image"], vignette.inputs[6])
    tree.links.new(shade, vignette.inputs[7])
    out = n("NodeGroupOutput")
    tree.links.new(vignette.outputs[2], out.inputs[0])


def configure_render():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.frame_start, scene.frame_end = 1, FRAMES
    scene.render.fps = FPS
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 96
    scene.render.use_persistent_data = True
    c = scene.cycles
    c.device = "GPU"
    c.samples = 64
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.adaptive_min_samples = 16
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 8
    c.glossy_bounces = 4
    c.transparent_max_bounces = 12
    c.volume_bounces = 0
    c.volume_biased = True
    c.volume_step_rate = 1.0
    c.sample_clamp_indirect = 8.0
    c.blur_glossy = 0.6
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.1


def build():
    clear_scene()
    scene = bpy.context.scene
    mats = make_materials()

    spin = link(bpy.data.objects.new("Stormbreaker_Spin", None))
    head_height = HOVER - HANDLE_BOTTOM
    weapon = link(bpy.data.objects.new("Stormbreaker", None), spin)
    # Tilt about the weapon's middle so it stays centred on the spin axis.
    pivot = Vector((0, 0, -0.45))
    base = Vector((0, 0, head_height + pivot.z))
    rot = Matrix.Rotation(TILT, 3, "Y")
    weapon.location = base - rot @ pivot
    weapon.rotation_euler = (0, TILT, 0)
    drive(spin, "rotation_euler", f"2*pi*(frame-1)/{FRAMES}", 2)
    head_world = weapon.location.copy()

    build_blade(mats, weapon)
    build_runes(mats, weapon)
    build_core(mats, weapon)
    build_hammer(mats, weapon)
    handle, cord = build_handle(mats, weapon)
    scatter(handle, splinter_prototype("Bark_Splinter", 0.030, 0.0022, mats["bark"]), 1700, 4, 0.22, 0.35, 1.15)
    scatter(cord, splinter_prototype("Cord_Fiber", 0.011, 0.00045, mats["cord"]), 9000, 8, 1.25, 0.4, 1.2)

    build_lightning(mats, spin, weapon, head_world)
    build_world()
    floor = build_floor()
    build_volumes(head_world)
    build_dust(mats)
    build_sparks(mats)
    build_lights(head_world, floor)
    build_camera()
    build_compositor()
    configure_render()
    scene.frame_set(1)
    return head_world


if __name__ == "__main__":
    build()
