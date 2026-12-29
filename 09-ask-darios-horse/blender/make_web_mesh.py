"""Runs inside Blender: decimate the high-poly horse (dense on the face), unwrap it, dump it for baking."""
import bpy
import numpy as np

ROOT = "/home/lukehadzic/ask-darios-horse/blender/"
EYE = np.array([0.0775, -1.0296, 1.8622])


def build(target_tris=170000):
    src = bpy.data.objects["Horse_HighPoly"]
    old = bpy.data.objects.get("Horse_Web")
    if old:
        bpy.data.objects.remove(old)
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = ob.data.name = "Horse_Web"
    src.users_collection[0].objects.link(ob)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.hide_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)

    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    f, z = -co[:, 1], co[:, 2]
    w = np.full(n, .72)
    w[(f > .55) & (z > 1.35)] = .50
    w[(f > .84) & (z > 1.42)] = .22
    eye = np.array([np.abs(co[:, 0]) - EYE[0], co[:, 1] - EYE[1], co[:, 2] - EYE[2]])
    w[np.sqrt((eye ** 2).sum(0)) < .045] = 0.0
    vg = ob.vertex_groups.new(name="dec")
    for val in np.unique(w):
        vg.add(np.nonzero(w == val)[0].tolist(), float(val), "REPLACE")
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = target_tris / (len(me.polygons) * 2)
    m.use_collapse_triangulate = True
    m.vertex_group = "dec"
    m.vertex_group_factor = 6.0
    bpy.ops.object.modifier_apply(modifier="dec")
    ob.vertex_groups.clear()
    me = ob.data
    print("decimated to", len(me.polygons))

    # two texture sets: 0 = head and neck, 1 = body
    me.materials.clear()
    for name in ("Horse_Head_Web", "Horse_Body_Web"):
        me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    c = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("center", c)
    c = c.reshape(-1, 3)
    f, z = -c[:, 1], c[:, 2]
    mat = np.where((f - .52) * .62 + (z - 1.46) * .78 > 0, 0, 1)
    mat[f < .3] = 1
    me.polygons.foreach_set("material_index", mat.astype(np.int32))
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    for k in (0, 1):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        me.polygons.foreach_set("select", mat == k)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=np.radians(68), island_margin=.0025, area_weight=.6, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    dump(ob, mat)
    return ob


def dump(ob, mat):
    me = ob.data
    n, t = len(me.vertices), len(me.polygons)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    F = np.empty(t * 3, np.int32)
    me.loops.foreach_get("vertex_index", F)
    uv = np.empty(t * 6, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    np.savez(ROOT + "cache/web.npz", V=np.stack([co[:, 0], -co[:, 1], co[:, 2]], 1), F=F.reshape(-1, 3),
             UV=uv.reshape(-1, 3, 2), M=mat)


def set_normals(ob):
    """Shade with the sculpt's analytic normals, then store tangents for the baker."""
    d = np.load(ROOT + "cache/web_normals.npz")
    N = d["N"]
    me = ob.data
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(np.stack([N[:, 0], -N[:, 1], N[:, 2]], 1).tolist())
    me.calc_tangents(uvmap="UVMap")
    L = len(me.loops)
    T, S, NN = np.empty(L * 3, np.float32), np.empty(L, np.float32), np.empty(L * 3, np.float32)
    me.loops.foreach_get("tangent", T)
    me.loops.foreach_get("bitangent_sign", S)
    me.loops.foreach_get("normal", NN)
    np.savez(ROOT + "cache/web_tangents.npz", T=T.reshape(-1, 3), S=S, N=NN.reshape(-1, 3))
    me.free_tangents()
