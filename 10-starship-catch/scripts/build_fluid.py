"""Real Blender gas simulation for pad steam and dust, with a resumable OpenVDB cache."""
import os
import time
import bpy
from scene_utils import collection

ROOT = '/home/lukehadzic/starship-catch/'


def fluid_material():
    mat = bpy.data.materials.new('Fluid | simulated steam density and color')
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    links = mat.node_tree.links
    out = nodes.new('ShaderNodeOutputMaterial')
    vol = nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.62, 0.66, 0.70, 1)
    vol.inputs['Density'].default_value = 1.0
    vol.inputs['Anisotropy'].default_value = 0.25
    vol.inputs['Emission Strength'].default_value = 0.0
    density = nodes.new('ShaderNodeAttribute')
    density.attribute_name = 'density'
    multiplier = nodes.new('ShaderNodeMath')
    multiplier.operation = 'MULTIPLY'
    multiplier.inputs[1].default_value = 0.23
    links.new(density.outputs['Fac'], multiplier.inputs[0])
    links.new(multiplier.outputs[0], vol.inputs['Density'])
    links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def make_flow(name, loc, scale, col, parent, start, end, velocity, density=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    col.objects.link(obj)
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = parent
    obj.hide_render = True
    obj.display_type = 'WIRE'
    mod = obj.modifiers.new('Fluid inflow', 'FLUID')
    mod.fluid_type = 'FLOW'
    settings = mod.flow_settings
    settings.flow_type = 'SMOKE'
    settings.flow_behavior = 'INFLOW'
    settings.volume_density = min(1,density)
    settings.density = min(1,density)
    settings.surface_distance = 1.2
    settings.use_initial_velocity = True
    settings.velocity_coord = velocity
    settings.velocity_factor = 1.0
    if hasattr(settings, 'smoke_color'):
        settings.smoke_color = (0.55, 0.58, 0.62)
    keys = [(1, False), (max(1, start - 1), False), (start, True), (end, True)]
    if end < 480:
        keys.append((end + 1, False))
    for frame, active in keys:
        settings.use_inflow = active
        settings.keyframe_insert(data_path='use_inflow', frame=frame)
    return obj


def build_fluid_smoke(m, ship, resolution=48, end=480, tag='v1'):
    t0 = time.time()
    col = collection('07 EXHAUST | simulated gas domain')
    flow_col = collection('07 EXHAUST | fluid inflow sources')
    cache_dir = ROOT + 'cache/fluid-' + tag + '/'
    os.makedirs(cache_dir, exist_ok=True)
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 40))
    domain = bpy.context.object
    domain.name = 'Fluid domain | pad steam and dust'
    for old in list(domain.users_collection):
        old.objects.unlink(domain)
    col.objects.link(domain)
    domain.scale = (35, 35, 45)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    domain.display_type = 'WIRE'
    mod = domain.modifiers.new('Simulated coastal steam', 'FLUID')
    mod.fluid_type = 'DOMAIN'
    ds = mod.domain_settings
    ds.domain_type = 'GAS'
    ds.resolution_max = int(resolution)
    ds.cache_frame_start = 1
    ds.cache_frame_end = int(end)
    ds.cache_directory = cache_dir
    ds.cache_type = 'ALL'
    ds.cache_resumable = True
    ds.use_adaptive_domain = True
    ds.adapt_threshold = 0.02
    ds.adapt_margin = 2
    ds.use_noise = True
    ds.noise_scale = 2
    ds.noise_strength = 0.7
    ds.noise_pos_scale = 2
    ds.noise_time_anim = 1.0
    try:
        ds.openvdb_cache_compress_type = 'ZIP'
    except Exception:
        pass
    if hasattr(ds, 'fluid_group'):
        ds.fluid_group = flow_col
    domain.data.materials.append(fluid_material())
    # The ground is a collision surface, not a visible second floor.
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, -1.2))
    ground = bpy.context.object
    ground.name = 'Fluid ground collision'
    for old in list(ground.users_collection):
        old.objects.unlink(ground)
    col.objects.link(ground)
    ground.scale = (100, 100, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ground.hide_render = True
    ground.display_type = 'WIRE'
    em = ground.modifiers.new('Ground collision', 'FLUID')
    em.fluid_type = 'EFFECTOR'
    em.effector_settings.effector_type = 'COLLISION'
    em.effector_settings.surface_distance = 0.5
    # Pad deluge and dust begin as the vehicle nears the tower; the engine inflow follows the ship.
    make_flow('Fluid inflow | pad deluge A', (-8, -5, 2), (4, 3, 2), flow_col, None, 205, 480, (1.8, 0.4, 4.0), 1.1)
    make_flow('Fluid inflow | pad deluge B', (9, 5, 2), (4, 3, 2), flow_col, None, 225, 480, (-1.5, -0.5, 3.5), 1.0)
    make_flow('Fluid inflow | dust', (0, 0, 1), (7, 5, 1), flow_col, None, 265, 480, (0.3, 0.2, 1.8), 0.65)
    make_flow('Fluid inflow | engine exhaust', (0, 0, -16), (2.0, 2.0, 4.0), flow_col, ship['root'], 25, 312, (0, 0, -18), 0.085)
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    domain.select_set(True)
    bpy.context.view_layer.objects.active = domain
    print('FLUID_BAKE_START', resolution, end, cache_dir, flush=True)
    bpy.ops.fluid.bake_all()
    files = []
    for base, dirs, names in os.walk(cache_dir):
        for name in names:
            path = os.path.join(base, name)
            files.append(path)
    report = {'resolution': resolution, 'end': end, 'seconds': round(time.time() - t0, 3),
              'files': len(files), 'bytes': sum(os.path.getsize(p) for p in files),
              'cache_directory': cache_dir, 'baked': bool(ds.has_cache_baked_data)}
    print('FLUID_BAKE_DONE', report, flush=True)
    return {'domain': domain, 'collection': col, 'flow_collection': flow_col, 'report': report}
