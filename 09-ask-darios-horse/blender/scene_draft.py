"""Runs inside Blender: load a mesh cache into the Horse collection."""
import bpy
import numpy as np

ROOT = "/home/lukehadzic/ask-darios-horse/blender/"


def collection(name="Horse"):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def mesh_object(name, V, F, col=None):
    """V in model space (x, f, z); F is an (n, k) index array."""
    old = bpy.data.objects.get(name)
    if old:
        me = old.data
        bpy.data.objects.remove(old)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    W = np.stack([V[:, 0], -V[:, 1], V[:, 2]], 1).astype(np.float32)
    F = F[:, ::-1]                       # mirroring f flips the winding
    k = F.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(W))
    me.vertices.foreach_set("co", W.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel().astype(np.int32))
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    (col or collection()).objects.link(ob)
    return ob


def load(cache, name="Horse_Body"):
    d = np.load(ROOT + "cache/" + cache)
    ob = mesh_object(name, d["V"], d["F"])
    return ob


def quick_eyes(c, r):
    for s in (1, -1):
        n = "Draft_Eye_" + ("L" if s > 0 else "R")
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n])
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=(s * c[0], -c[1], c[2]))
        o = bpy.context.object
        o.name = n
        bpy.ops.object.shade_smooth()


def coat_material(name="Horse_Coat_HighPoly"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Coat"
    ro = nt.nodes.new("ShaderNodeAttribute")
    ro.attribute_name = "Roughness"
    out.location, b.location, col.location, ro.location = (400, 0), (100, 0), (-200, 100), (-200, -100)
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(ro.outputs["Fac"], b.inputs["Roughness"])
    b.inputs["Sheen Weight"].default_value = .12
    b.inputs["Sheen Roughness"].default_value = .4
    b.inputs["Specular IOR Level"].default_value = .42
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


def load_coloured(cache, name="Horse_HighPoly"):
    d = np.load(ROOT + "cache/" + cache)
    ob = mesh_object(name, d["V"], d["F"])
    C = d["C"]
    a = ob.data.color_attributes.new("Coat", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([C[:, :3], np.ones((len(C), 1), np.float32)], 1).ravel())
    r = ob.data.attributes.new("Roughness", "FLOAT", "POINT")
    r.data.foreach_set("value", C[:, 3].copy())
    ob.data.materials.append(coat_material())
    return ob


def light_rig():
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.50, .60, .72, 1)
    bg.inputs[1].default_value = .55
    old = bpy.data.objects.get("Light")
    if old:
        old.hide_render = True
        old.hide_set(True)
    from mathutils import Vector
    for n, kind, loc, energy, size, colr in (
            ("Sun_Key", "AREA", (3.2, -3.4, 4.6), 420, 1.6, (1, .90, .76)),
            ("Fill", "AREA", (-3.5, -3.0, 2.2), 90, 3.0, (.75, .86, 1)),
            ("Rim", "AREA", (-2.0, 2.6, 3.8), 300, 1.6, (1, .93, .82))):
        o = bpy.data.objects.get(n)
        if not o:
            l = bpy.data.lights.new(n, kind)
            o = bpy.data.objects.new(n, l)
            collection("Horse_Lights").objects.link(o)
        o.data.energy, o.data.size, o.data.color = energy, size, colr
        o.location = loc
        o.rotation_euler = (Vector(loc) - Vector((0, -.9, 1.6))).to_track_quat("Z", "Y").to_euler()
