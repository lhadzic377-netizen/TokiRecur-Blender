"""Validate the editable scene and write a machine-readable checkpoint report."""
import bpy
import json
import math
import os
from mathutils import Vector

ROOT = '/home/lukehadzic/starship-catch/'
scene = bpy.context.scene
report = {'checks': {}, 'contacts': [], 'engine_states': [], 'warnings': []}

def check(name, condition, detail):
    report['checks'][name] = {'pass': bool(condition), 'detail': detail}
    if not condition:
        report['warnings'].append(name + ': ' + str(detail))

ship_root = bpy.data.objects.get('SHIP_42_ROOT')
tower_root = bpy.data.objects.get('TOWER_ROOT')
hull = bpy.data.objects.get('Ship_42 | stainless pressure hull')
tower_mesh = bpy.data.objects.get('Tower | 146 m lattice, platforms, ladders and cable trays')
tiles = bpy.data.objects.get('Ship_42 | individual hexagonal heat tiles')
check('ship_root', ship_root is not None, ship_root.name if ship_root else 'missing')
check('tower_root', tower_root is not None, tower_root.name if tower_root else 'missing')
if hull:
    zs = [v.co.z for v in hull.data.vertices]
    xs = [v.co.x for v in hull.data.vertices]
    ys = [v.co.y for v in hull.data.vertices]
    dims = [max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs)]
    check('ship_dimensions_m', abs(dims[2]-52) < .02 and abs(dims[0]-9) < .08 and abs(dims[1]-9) < .08, dims)
else:
    check('ship_dimensions_m', False, 'hull missing')
if tower_mesh:
    zmax = max(v.co.z for v in tower_mesh.data.vertices)
    check('tower_height_m', abs(zmax-146) < .02 and abs(tower_root.get('height_m', 0)-146) < .001,
          {'nominal_m': tower_root.get('height_m'), 'outer_steel_max_m': zmax})
check('heat_tiles', tiles is not None and tiles.get('tile_count', 0) > 2000,
      tiles.get('tile_count') if tiles else 'missing')
check('frame_range', scene.frame_start == 1 and scene.frame_end == 480, [scene.frame_start, scene.frame_end])
check('frame_rate', scene.render.fps == 24 and scene.render.fps_base == 1.0, [scene.render.fps, scene.render.fps_base])
check('resolution', scene.render.resolution_x == 3840 and scene.render.resolution_y == 2160 and scene.render.resolution_percentage == 100,
      [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage])
check('cycles', scene.render.engine == 'CYCLES', scene.render.engine)
check('sample_cap', scene.cycles.samples == 512, scene.cycles.samples)
check('adaptive_threshold', abs(scene.cycles.adaptive_threshold - .01) < 1e-6, scene.cycles.adaptive_threshold)
check('exr_16bit', scene.render.image_settings.file_format == 'OPEN_EXR' and scene.render.image_settings.color_depth == '16',
      [scene.render.image_settings.file_format, scene.render.image_settings.color_depth])
check('neutral_display_transform', scene.view_settings.view_transform == 'Khronos PBR Neutral', scene.view_settings.view_transform)
check('motion_blur', scene.render.use_motion_blur and abs(scene.render.motion_blur_shutter - .5) < 1e-6,
      [scene.render.use_motion_blur, scene.render.motion_blur_shutter])
check('volume_settings', scene.cycles.volume_biased and scene.cycles.volume_max_steps == 128 and not scene.cycles.use_volume_guiding,
      [scene.cycles.volume_biased, scene.cycles.volume_max_steps, scene.cycles.use_volume_guiding])
fluid = bpy.data.objects.get('Fluid domain | pad steam and dust')
if fluid:
    ds = fluid.modifiers[0].domain_settings
    cache = ds.cache_directory
    first = os.path.join(cache, 'data', 'fluid_data_0001.vdb')
    last = os.path.join(cache, 'data', 'fluid_data_0480.vdb')
    check('fluid_cache', ds.has_cache_baked_data and ds.cache_frame_end == 480 and ds.resolution_max == 64
          and os.path.exists(first) and os.path.exists(last),
          {'baked': ds.has_cache_baked_data, 'end': ds.cache_frame_end, 'resolution': ds.resolution_max,
           'first_exists': os.path.exists(first), 'last_exists': os.path.exists(last), 'directory': cache})
else:
    check('fluid_cache', False, 'fluid domain missing')
markers = sorted([(m.frame, m.camera.name if m.camera else None) for m in scene.timeline_markers], key=lambda row: row[0])
check('camera_cuts', [f for f, _ in markers] == [1, 121, 229, 361], markers)
check('no_horse_or_booster', not any(o.name.startswith(('Horse_', 'Draft_')) or 'booster' in o.name.lower() for o in bpy.data.objects),
      [o.name for o in bpy.data.objects if o.name.startswith(('Horse_', 'Draft_')) or 'booster' in o.name.lower()])

# Contact positions are evaluated in world space at the actual animation frames.
ship = [o for o in bpy.data.objects if o.name.startswith('Catch contact ')]
arms = [o for o in bpy.data.objects if o.name.startswith('Chopstick arm ') and o.type == 'EMPTY' and 'pivot' in o.name]
for frame in (1, 73, 145, 229, 289, 312, 313, 314, 337, 361, 420, 480):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    row = {'frame': frame, 'pairs': []}
    for contact in sorted(ship, key=lambda o: o.name):
        side = 1 if contact.name.endswith('L') else -1
        arm = next((a for a in arms if a.get('side') == side), None)
        if arm is None:
            continue
        rail = arm.matrix_world @ Vector((-9.0, -side * .5, 0.0))
        point = contact.matrix_world.translation
        row['pairs'].append({'side': side, 'distance_m': (point-rail).length,
                             'ship_xyz': list(point), 'rail_xyz': list(rail)})
    report['contacts'].append(row)
contact_313 = next(r for r in report['contacts'] if r['frame'] == 313)
check('contact_at_13_seconds', len(contact_313['pairs']) == 2 and all(p['distance_m'] < .002 for p in contact_313['pairs']), contact_313)
post = [p['distance_m'] for r in report['contacts'] if r['frame'] >= 313 for p in r['pairs']]
check('post_catch_contact_stability', max(post) < .30, max(post))
pre = [p['distance_m'] for r in report['contacts'] if r['frame'] < 313 for p in r['pairs']]
check('pre_catch_clearance', min(pre) > .02, {'minimum_m': min(pre), 'note': 'Positive clearance until the exact contact frame; close approach is intentional'})

# Verify the actual render visibility of each joined plume at the event boundaries.
for frame in (1, 24, 25, 144, 145, 288, 289, 312, 313, 480):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    states = []
    for i in range(6):
        obj = bpy.data.objects.get('Exhaust %02d | joined volumetric plume' % (i+1))
        assert obj is not None and obj.parent is not None
        states.append(not obj.hide_render and min(obj.parent.scale) > .75)
    report['engine_states'].append({'frame': frame, 'active_engines': [i for i, on in enumerate(states) if on]})
expected = {1: [], 24: [], 25: [0,1,2], 144: [0,1,2], 145: [0,1], 288: [0,1], 289: [0], 312: [0], 313: [], 480: []}
for row in report['engine_states']:
    check('engines_frame_%d' % row['frame'], row['active_engines'] == expected[row['frame']], row)

# Finite geometry check catches accidental NaN/Infinity coordinates from procedural construction.
finite = True
for mesh in bpy.data.meshes:
    for vert in mesh.vertices:
        if not all(math.isfinite(v) for v in vert.co):
            finite = False
            break
    if not finite:
        break
check('finite_geometry', finite, 'all mesh vertices finite')
scene.frame_set(313)
report['object_count'] = len(bpy.data.objects)
report['mesh_count'] = len(bpy.data.meshes)
report['blend_bytes'] = os.path.getsize(bpy.data.filepath)
report['passed'] = all(c['pass'] for c in report['checks'].values())
with open(ROOT + 'cache/validation.json', 'w') as f:
    json.dump(report, f, indent=2)
print('VALIDATION_PASSED', report['passed'], 'checks', len(report['checks']), 'warnings', report['warnings'], flush=True)
print('VALIDATION_REPORT', ROOT + 'cache/validation.json', flush=True)
if not report['passed']:
    raise RuntimeError('Scene validation failed; see cache/validation.json')
