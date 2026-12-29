"""Shared, dependency-free Blender construction helpers for the Starship film."""
import math
import random
from mathutils import Vector
import bpy

ROOT = "/home/lukehadzic/starship-catch/"


def collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def link(obj, col):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def empty(name, loc=(0, 0, 0), col=None, parent=None, size=1.0):
    obj = bpy.data.objects.new(name, None)
    (col or bpy.context.scene.collection).objects.link(obj)
    obj.empty_display_type = 'PLAIN_AXES'
    obj.empty_display_size = size
    obj.parent = parent
    obj.location = loc
    return obj


def mesh_object(name, verts, faces, col, materials=None, indices=None, parent=None, smooth=False):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.parent = parent
    if materials:
        for mat in materials:
            mesh.materials.append(mat)
    if indices is not None:
        for poly, index in zip(mesh.polygons, indices):
            poly.material_index = int(index)
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    return obj


def box(name, center, size, mat, col, parent=None, bevel=0.0, rotation=None):
    x, y, z = [v * 0.5 for v in size]
    verts = [(-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
             (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z)]
    faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
    obj = mesh_object(name, verts, faces, col, [mat] if mat else None, parent=parent)
    obj.location = center
    if rotation is not None:
        obj.rotation_euler = rotation
    if bevel:
        mod = obj.modifiers.new("Soft manufactured edges", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
    return obj


def cylinder(name, center, radius, depth, mat, col, parent=None, vertices=32, rotation=None, radius2=None):
    radius2 = radius if radius2 is None else radius2
    verts = []
    for z, r in ((-depth * 0.5, radius), (depth * 0.5, radius2)):
        for i in range(vertices):
            a = 2 * math.pi * i / vertices
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = []
    for i in range(vertices):
        j = (i + 1) % vertices
        faces.append((i, j, vertices + j, vertices + i))
    faces += [tuple(reversed(range(vertices))), tuple(range(vertices, 2 * vertices))]
    obj = mesh_object(name, verts, faces, col, [mat] if mat else None, parent=parent, smooth=True)
    obj.location = center
    if rotation is not None:
        obj.rotation_euler = rotation
    return obj


def lathe(name, profile, mat, col, parent=None, segments=48, location=(0,0,0), smooth=True):
    """Profile is a list of (radius, z), ordered along the local Z axis."""
    verts = []
    for r, z in profile:
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = []
    for row in range(len(profile) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            a = row * segments + i
            b = row * segments + j
            faces.append((a, b, b + segments, a + segments))
    faces += [tuple(reversed(range(segments))), tuple(range((len(profile)-1)*segments, len(profile)*segments))]
    obj = mesh_object(name, verts, faces, col, [mat] if mat else None, parent=parent, smooth=smooth)
    obj.location = location
    return obj


def beam(name, a, b, width, mat, col, parent=None, depth=None):
    a, b = Vector(a), Vector(b)
    delta = b - a
    length = delta.length
    if length < 1e-6:
        return None
    obj = box(name, (a + b) * 0.5, (width, depth or width, length), mat, col, parent=parent)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(delta.normalized())
    return obj


def curve(name, points, radius, mat, col, parent=None, cyclic=False):
    data = bpy.data.curves.new(name + "_Curve", 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 1
    data.bevel_depth = radius
    data.bevel_resolution = 2
    spline = data.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for p, co in zip(spline.points, points):
        p.co = (*co, 1)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.parent = parent
    data.materials.append(mat)
    return obj


def text(name, body, loc, size, mat, col, parent=None, rotation=(0,0,0), align='CENTER'):
    data = bpy.data.curves.new(name + "_Text", 'FONT')
    data.body = body
    data.align_x = align
    data.align_y = 'CENTER'
    data.size = size
    data.extrude = 0.008
    data.bevel_depth = 0.003
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rotation
    data.materials.append(mat)
    return obj


class MeshBuilder:
    """Batch many box beams into one mesh, keeping the scene responsive."""
    def __init__(self):
        self.verts = []
        self.faces = []
        self.indices = []

    def add_box(self, center, size, mat=0, rotation=None):
        center = Vector(center)
        x, y, z = [v * 0.5 for v in size]
        local = [Vector(v) for v in [(-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
                                    (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z)]]
        if rotation is not None:
            local = [rotation @ v for v in local]
        offset = len(self.verts)
        self.verts.extend([tuple(center + v) for v in local])
        faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        self.faces.extend([tuple(offset + i for i in f) for f in faces])
        self.indices.extend([mat] * len(faces))

    def add_beam(self, a, b, width, mat=0, depth=None):
        a, b = Vector(a), Vector(b)
        delta = b - a
        if delta.length < 1e-6:
            return
        z = delta.normalized()
        helper = Vector((0,0,1)) if abs(z.z) < 0.92 else Vector((1,0,0))
        x = z.cross(helper).normalized()
        y = z.cross(x).normalized()
        depth = depth or width
        offset = len(self.verts)
        for p in (a, b):
            for sx, sy in ((-1,-1), (1,-1), (1,1), (-1,1)):
                self.verts.append(tuple(p + x * sx * width * 0.5 + y * sy * depth * 0.5))
        faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        self.faces.extend([tuple(offset + i for i in f) for f in faces])
        self.indices.extend([mat] * len(faces))

    def finish(self, name, col, materials, parent=None, smooth=False):
        return mesh_object(name, self.verts, self.faces, col, materials, self.indices, parent, smooth)


def principled(name, color, metallic=0.0, roughness=0.5, emission=None, strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color[:3], 1)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if emission is not None:
        bsdf.inputs['Emission Color'].default_value = (*emission[:3], 1)
        bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def add_noise_bump(mat, scale=35.0, strength=0.18, distance=0.08, detail=3.0):
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = scale
    tex.inputs['Detail'].default_value = detail
    tex.inputs['Roughness'].default_value = 0.72
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = distance
    links.new(tex.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return tex


def add_color_noise(mat, colors, scale=5.0, detail=3.0):
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = scale
    tex.inputs['Detail'].default_value = detail
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    for i, (position, color) in enumerate(colors):
        element = ramp.color_ramp.elements[0] if i == 0 else ramp.color_ramp.elements.new(position)
        element.position = position
        element.color = (*color[:3], 1)
    links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    return tex


def emission(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    em = nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color[:3], 1)
    em.inputs['Strength'].default_value = strength
    mat.node_tree.links.new(em.outputs[0], out.inputs['Surface'])
    return mat


def volume(name, color, density=1.0, emission_color=None, emission_strength=0.0, anisotropy=0.15):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    vol = nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (*color[:3], 1)
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    if emission_color is not None:
        vol.inputs['Emission Color'].default_value = (*emission_color[:3], 1)
        vol.inputs['Emission Strength'].default_value = emission_strength
    mat.node_tree.links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def point_light(name, loc, color, energy, col, parent=None, radius=1.0):
    data = bpy.data.lights.new(name, 'POINT')
    data.color = color
    data.energy = energy
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    return obj


def area_light(name, loc, target, color, energy, size, col):
    data = bpy.data.lights.new(name, 'AREA')
    data.color = color
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    return obj


def camera(name, loc, target, lens, col, focus=None, fstop=11):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.sensor_width = 36
    data.clip_start = 0.5
    data.clip_end = 30000
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    if focus is not None:
        data.dof.use_dof = True
        data.dof.focus_object = focus
        data.dof.aperture_fstop = fstop
        data.dof.aperture_blades = 9
    return obj


def all_fcurves(id_block):
    ad = id_block.animation_data
    if not ad or not ad.action:
        return []
    action = ad.action
    if hasattr(action, 'fcurves'):
        return list(action.fcurves)
    curves = []
    for layer in action.layers:
        for strip in layer.strips:
            if hasattr(strip, 'channelbags'):
                for bag in strip.channelbags:
                    curves.extend(list(bag.fcurves))
    return curves


def interpolation(id_block, mode='BEZIER'):
    for fc in all_fcurves(id_block):
        for key in fc.keyframe_points:
            key.interpolation = mode
            if mode == 'BEZIER':
                key.handle_left_type = 'AUTO_CLAMPED'
                key.handle_right_type = 'AUTO_CLAMPED'


def key_loc(obj, frame, value):
    obj.location = value
    obj.keyframe_insert(data_path='location', frame=frame)


def key_rot(obj, frame, value):
    obj.rotation_euler = value
    obj.keyframe_insert(data_path='rotation_euler', frame=frame)


def key_scale(obj, frame, value):
    obj.scale = value
    obj.keyframe_insert(data_path='scale', frame=frame)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
