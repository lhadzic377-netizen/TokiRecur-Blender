"""Flight-path, catch mechanics, engine events, cameras and buoyant steam puffs."""
import math
import random
from mathutils import Vector
import bpy
from scene_utils import (collection, empty, key_loc, key_rot, key_scale, interpolation,
                         camera, look_at, volume)


def F(seconds):
    return 1 + int(round(seconds * 24))


def animate_ship(ship):
    root = ship['root']
    root.rotation_mode = 'XYZ'
    # Position is the engine-plane centre; rotation is a belly-first flip into the vertical catch attitude.
    keys = [
        (F(0), (-97,0,152), (90,0,-67)),
        (F(1), (-86,0,137), (90,0,-67)),
        (F(3), (-57,0,106), (90,0,-67)),
        (F(4), (-45,0,97), (47,0,-61)),
        (F(5), (-34,0,91), (0,10,0)),
        (F(6), (-24,0,84), (0,9,0)),
        (F(9.5), (-7.5,0,76), (0,5,0)),
        (F(11.5), (-1.5,0,73.65), (0,1.6,0)),
        (F(12), (-.35,0,73.25), (0,.4,0)),
        (F(12.5), (0,0,72.92), (0,0,0)),
        (F(13), (0, 0, 72.5), (0, 0, 0)),
        (F(13.36), (0,0,71.94), (0,0,0)),
        (F(14), (0, 0, 72.26), (0, 0, 0)),
        (F(15), (0, 0, 72.2), (0, 0, 0.20)),
        (F(16.3), (0,0,72.24), (0,0,-.16)),
        (F(18), (0,0,72.18), (0,0,.08)),
        (F(20), (0,0,72.2), (0,0,0)),
    ]
    for frame, loc, deg in keys:
        key_loc(root, frame, loc)
        key_rot(root, frame, tuple(math.radians(v) for v in deg))
    interpolation(root, 'BEZIER')
    from scene_utils import all_fcurves
    for fc in all_fcurves(root):
        if fc.data_path == 'location' and fc.array_index == 2:
            for key in fc.keyframe_points:
                if key.co.x == F(13):
                    key.handle_left_type = key.handle_right_type = 'FREE'
                    key.handle_left.y = key.handle_right.y = 72.5
    root['flight_profile'] = 'Belly-first descent; ignition 1 s; flip 3 s; 3->2 engines 6 s; 2->1 12 s; contact/shutdown 13 s'
    # Control surfaces move through the flip and relax after the catch.
    for pivot in ship['flaps']:
        side = pivot['side']
        forward = pivot['forward']
        pivot.rotation_mode = 'XYZ'
        values = [(F(0), 0.30), (F(3), 0.48), (F(5), 0.12), (F(9.5), 0.0),
                  (F(13), 0.07), (F(15), -0.025), (F(20), 0.0)]
        for frame, angle in values:
            a = side * angle * (1.0 if forward else -0.75)
            key_rot(pivot, frame, (0, a, 0))
        interpolation(pivot, 'BEZIER')
    # Raptor gimbal motion is deliberately small; the airframe follows the planned path.
    for engine in ship['engines']:
        if engine['vacuum']:
            continue
        root_e = engine['root']
        root_e.rotation_mode = 'XYZ'
        for frame, x, y in ((F(1), 0, 0), (F(3), 2.5, -1.5), (F(5), -2.0, 2.0),
                            (F(6), 1.0, -1.0), (F(9.5), -1.0, 0.5), (F(12), 0.5, 0), (F(13), 0, 0)):
            key_rot(root_e, frame, (math.radians(x), math.radians(y), 0))
        interpolation(root_e, 'BEZIER')


def animate_engines(ship):
    # Centre engine indices 0, 1, 2; outer vacuum engines 3, 4, 5 never light.
    events = sorted({1,24,25,28,144,145,288,289,312,313,480,*range(30,313,3)})
    for engine in ship['engines']:
        i = engine['index']
        flame = engine['flame']
        flame_mesh = engine.get('flame_mesh')
        light = engine['light']
        for frame in events:
            if engine['vacuum']:
                on = False
            elif frame < F(1):
                on = False
            elif frame >= F(13):
                on = False
            elif i == 2 and frame >= F(6):
                on = False
            elif i == 1 and frame >= F(12):
                on = False
            else:
                on = True
            # A short ignition ramp, then a hard shutdown at contact.
            scale = 1.0 if on else 0.001
            if on and frame == F(1):
                scale = 0.82
            key_scale(flame, frame, (scale, scale, scale * (1.65+.07*math.sin(2.14*frame+i)) if on else scale))
            if flame_mesh is not None:
                flame_mesh.hide_render = not on
                flame_mesh.keyframe_insert(data_path='hide_render', frame=frame)
            for obj in flame.children:
                if obj.name.startswith('Thermal wake'):
                    obj.hide_render = not on
                    obj.keyframe_insert(data_path='hide_render',frame=frame)
            light.hide_render = not on
            light.keyframe_insert(data_path='hide_render', frame=frame)
            light.data.energy = 18000.0 * scale if on else 0.0
            light.data.keyframe_insert(data_path='energy', frame=frame)
        interpolation(flame, 'LINEAR')
        if flame_mesh is not None:
            interpolation(flame_mesh, 'CONSTANT')
        interpolation(light, 'CONSTANT')
        interpolation(light.data, 'LINEAR')
        flame['engine_index'] = i
        flame['fuel'] = 'Liquid methane / liquid oxygen'


def animate_tower(tower):
    carriage = tower['carriage']
    for frame, z in ((1,105.0),(301,105.0),(313,105.5),(F(13.36),104.94),(F(14),105.26),
                     (F(15),105.2),(F(16.3),105.24),(F(18),105.18),(F(20),105.2)):
        key_loc(carriage, frame, (0,0,z))
    interpolation(carriage, 'BEZIER')
    from scene_utils import all_fcurves
    for fc in all_fcurves(carriage):
        for k in fc.keyframe_points:
            if k.co.x == 301:
                k.interpolation = 'LINEAR'
    for arm in tower['arms']:
        side = arm['side']
        pivot = arm['pivot']
        pivot.rotation_mode = 'XYZ'
        # Open arms leave the incoming vehicle clear; the rails close only after it is between them.
        for frame, angle in ((1,.58),(F(9.5),.58),(F(11.5),.34),(F(12.5),.08),
                             (F(12.88),0),(F(20),0)):
            key_rot(pivot, frame, (0,0,-side*angle))
        interpolation(pivot, 'BEZIER')
        pivot['contact_frame'] = F(13)
        pivot['contact_world_xyz'] = (0, side * 4.9, 106.5)


def make_smoke_material(base):
    mat = base.copy()
    mat.name = 'Pad | animated turbulent steam density'
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    vol = next(n for n in nodes if n.type == 'PRINCIPLED_VOLUME')
    coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 3.8
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.72
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0,0,0,1)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.65,0.65,0.65,1)
    links.new(coord.outputs['Generated'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], vol.inputs['Density'])
    return mat


def build_steam(m):
    """Integrate buoyant, wind-blown puffs at 24 Hz; all motion remains editable keys.

    This is a lightweight procedural fluid proxy, not a cached Navier-Stokes solve.
    It keeps the checkpoint and final render resumable within the approved disk cap.
    """
    col = collection('07 EXHAUST | steam and dust')
    mat = make_smoke_material(m['smoke'])
    rng = random.Random(2026)
    puffs = []
    for i in range(24):
        root = empty('Steam puff %02d | integrated trajectory' % i, (0,0,0), col, None, 0.5)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=(0,0,0))
        obj = bpy.context.object
        obj.name = 'Steam puff %02d | volume' % i
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        col.objects.link(obj)
        obj.parent = root
        obj.data.materials.append(mat)
        obj.display_type = 'WIRE'
        start = F(8.5) + (i % 8) * 5
        origin = Vector((rng.uniform(-13,13), rng.uniform(-10,10), rng.uniform(1.0,3.0)))
        velocity = Vector((rng.uniform(-1.8,1.8), rng.uniform(-1.2,1.2), rng.uniform(1.0,2.8)))
        wind = Vector((0.42,0.16,0.10))
        size = rng.uniform(3.0,6.5)
        root['simulation'] = '24 Hz buoyant puff integration with drag and wind; procedural fluid proxy'
        root['start_frame'] = start
        for frame, hidden in ((1, True), (max(1, start - 1), True), (start, False)):
            obj.hide_render = hidden
            obj.keyframe_insert(data_path='hide_render', frame=frame)
        interpolation(obj, 'CONSTANT')
        # Integrate velocity with linear drag and buoyancy, then key the resulting trajectory.
        pos = origin.copy()
        vel = velocity.copy()
        previous = 1
        for frame in range(1, F(20) + 1, 4):
            if frame < start:
                key_loc(root, frame, origin)
                key_scale(root, frame, (0.001,0.001,0.001))
                previous = frame
                continue
            dt = (frame - previous) / 24.0
            # Buoyancy decreases as the puff expands; drag limits the plume speed.
            vel.z += (0.42 - 0.018 * max(0, frame - start) / 24.0) * dt
            vel *= max(0.0, 1.0 - 0.10 * dt)
            pos += (vel + wind) * dt
            t = max(0.0, (frame - start) / 24.0)
            s = size * min(1.0, 0.18 + t * 0.32) * (1.0 + t * 0.08)
            key_loc(root, frame, pos)
            key_scale(root, frame, (s * 1.25, s, s * 0.72))
            previous = frame
        interpolation(root, 'LINEAR')
        puffs.append(root)
    return {'collection': col, 'puffs': puffs, 'material': mat}


def build_cameras(ship):
    col = collection('06 CAMERAS | four-shot film')
    focus = ship['focus']
    a = camera('CAM A | wide marsh approach', (-120,-525,5.5), (-46,0,89), 52, col, focus, 11)
    b = camera('CAM B | long lens ground', (-148,-226,9), (-10,0,96), 54, col, focus, 9)
    c = camera('CAM C | aerial arm height', (-49,-83,106), (3,0,98.5), 28, col, focus, 9)
    d = camera('CAM D | hero pull-back', (-50,-104,126), (4,0,97), 33, col, focus, 10)
    # The last shot is a real camera move, not a digital zoom.
    for frame, loc, target in ((F(15),(-50,-104,126),(4,0,97)), (F(20),(-92,-304,151),(5,0,78))):
        d.location = loc
        look_at(d, target)
        d.keyframe_insert(data_path='location', frame=frame)
        d.keyframe_insert(data_path='rotation_euler', frame=frame)
    interpolation(d, 'BEZIER')
    scene = bpy.context.scene
    for frame, cam, name in ((F(0),a,'A | wide approach'), (F(5),b,'B | ground long lens'),
                             (F(9.5),c,'C | catch aerial'), (F(15),d,'D | hero pull-back')):
        marker = scene.timeline_markers.new(name, frame=frame)
        marker.camera = cam
    scene.camera = a
    return {'collection': col, 'A': a, 'B': b, 'C': c, 'D': d}


def animate_all(ship, tower, m, with_steam=True):
    animate_ship(ship)
    animate_engines(ship)
    animate_tower(tower)
    steam = build_steam(m) if with_steam else None
    cameras = build_cameras(ship)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = F(20) - 1
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene['film_title'] = 'Starship Flight 15 | Ship 42 tower catch'
    scene['film_duration_seconds'] = 20.0
    scene['contact_frame'] = F(13)
    scene['engine_events'] = '3 engines at 1 s; flip at 3 s; 2 at 6 s; 1 at 12 s; shutdown/contact at 13 s'
    scene.frame_set(1)
    return {'steam': steam, 'cameras': cameras}
