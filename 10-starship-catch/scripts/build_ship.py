"""Procedural Ship 42: hull, real heat tiles, flaps, catch fittings and six Raptors."""
import math
import random
from mathutils import Vector
import bpy
from scene_utils import (collection, empty, mesh_object, box, cylinder, lathe, beam, curve,
                         text, principled, emission, point_light, key_scale)


def radius_at(z):
    if z <= 36.0:
        return 4.5
    t = max(0.0, min(1.0, (z - 36.0) / 16.0))
    return max(0.035, 4.5 * max(0.0, 1.0 - t ** 1.72) ** 0.56)


def surface(theta, z, offset=0.0):
    r = radius_at(z) + offset
    # Very small panel waviness keeps the steel from reading as a perfect primitive.
    r += 0.012 * math.sin(theta * 7.0 + z * 0.63) + 0.006 * math.sin(theta * 17.0 - z * 0.31)
    return (r * math.cos(theta), r * math.sin(theta), z)


def build_hull(root, col, m):
    segments = 128
    zs = sorted(set([0.0, 0.8, 1.6, 2.4, 3.2, 4.0] +
                    [float(z) for z in range(5, 37)] +
                    [36.0 + i * 0.8 for i in range(1, 21)]))
    verts = []
    for z in zs:
        for i in range(segments):
            theta = 2 * math.pi * i / segments
            verts.append(surface(theta, z))
    faces, indices = [], []
    for row in range(len(zs) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append((row * segments + i, row * segments + j,
                          (row + 1) * segments + j, (row + 1) * segments + i))
            theta = 2 * math.pi * (i + 0.5) / segments
            z = (zs[row] + zs[row + 1]) * 0.5
            windward = math.sin(theta) < -0.10 and z < 51.6
            indices.append(1 if windward else 0)
    cylinder('Engine bay | thrust plate',(0,0,5.68),4.47,.12,m['steel_dark'],col,root,128)
    faces.append(tuple((len(zs) - 1) * segments + i for i in range(segments)))
    indices.append(0)
    hull = mesh_object('Ship_42 | stainless pressure hull', verts, faces, col,
                       [m['steel'], m['backing']], indices, root, True)
    hull['diameter_m'] = 9.0
    hull['length_m'] = 52.0

    # Circumferential welds sit just above the steel and below the tile faces.
    for n, z in enumerate([4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0,
                           22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0,
                           38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0]):
        vv, ff = [], []
        for dz in (-0.026, 0.026):
            for i in range(segments):
                theta = 2 * math.pi * i / segments
                vv.append(surface(theta, z + dz, 0.032))
        for i in range(segments):
            j = (i + 1) % segments
            ff.append((i, j, segments + j, segments + i))
        mesh_object('Weld ring %02d' % n, vv, ff, col, [m['steel_dark']], parent=root, smooth=True)
    # Longitudinal weld seams on the exposed steel half.
    for n, theta in enumerate([0.05, 0.42, 0.82, 1.22, 1.62, 2.02, 2.42, 2.82, 3.10]):
        points = [surface(theta, z, 0.045) for z in [4 + i * 1.0 for i in range(33)]]
        curve('Steel longitudinal weld %02d' % n, points, 0.018, m['steel_dark'], col, root)
    # A few subtle panel stamps and the vehicle number on the steel side.
    text('Ship number 42', '42', (0, 4.59, 25.5), 2.35, m['black'], col, root,
         rotation=(math.pi / 2, 0, math.pi))
    text('Ship name', 'SHIP', (0, 4.59, 28.0), 0.52, m['black'], col, root,
         rotation=(math.pi / 2, 0, math.pi))
    # Payload door outline, drawn as thin physical seams rather than a decal.
    door = [surface(math.pi/2+math.radians(a),z,.035)
            for z,angles in [(29, range(-20,21)),(34,range(20,-21,-1))] for a in angles]
    curve('Payload door perimeter', door, 0.027, m['steel_dark'], col, root, cyclic=True)
    for x in (-1.65, 1.65):
        for z in (29.5, 33.5):
            box('Payload door latch', (x*.94, 4.26, z), (0.20, 0.10, 0.32), m['steel_dark'], col, root, 0.025)
    return hull


def build_tiles(root, col, m):
    """Individual hexagonal prisms, combined into one mesh for efficient rendering."""
    rng = random.Random(42)
    verts, faces, indices = [], [], []
    materials = m['tiles'] + [m['backing'], m['tile_edge']]
    tile_count = 0
    row = 0
    z = .45
    while z < 51.35:
        r = max(radius_at(z), 0.25)
        span = 2.58 if z < 39 else max(0.65, 2.58 * (1.0 - (z - 39.0) / 15.0))
        n = max(3, int(math.ceil(r * span / .27)))
        for col_index in range(n):
            theta = -math.pi / 2 - span / 2 + (col_index + 0.5 + (row % 2) * 0.5) * span / n
            if theta < -math.pi / 2 - span / 2 or theta > -math.pi / 2 + span / 2:
                continue
            # A small number of missing tiles exposes the dark backing.
            if rng.random() < 0.006 and z < 40:
                continue
            hex_r = .545 * r * span / n
            z_r = .145
            offset = len(verts)
            for depth in (0.018, 0.078):
                for k in range(6):
                    a = math.pi / 6 + k * math.pi / 3
                    u = hex_r * math.cos(a)
                    v = z_r * math.sin(a)
                    zz = max(0.1, min(51.8, z + v))
                    tt = theta + u / max(r, 0.3)
                    verts.append(surface(tt, zz, depth))
            tile_mat = rng.choices(range(6), weights=[52,20,7,2,18,1])[0]
            faces.append(tuple(offset + 6 + k for k in range(6)))
            indices.append(tile_mat)
            faces.append(tuple(offset + k for k in reversed(range(6))))
            indices.append(6)
            for k in range(6):
                j = (k + 1) % 6
                faces.append((offset + k, offset + j, offset + 6 + j, offset + 6 + k))
                indices.append(7 if rng.random() < 0.22 else tile_mat)
            tile_count += 1
        z += .23
        row += 1
    obj = mesh_object('Ship_42 | individual hexagonal heat tiles', verts, faces, col,
                      materials, indices, root, False)
    obj['tile_count'] = tile_count
    obj['construction'] = 'Real hexagonal prisms with open gaps; not a texture'
    print('HEAT_TILES', tile_count, 'vertices', len(verts), 'faces', len(faces), flush=True)
    return obj


def build_flap(root, col, m, side, forward=True):
    label = ('Forward' if forward else 'Aft') + (' left' if side > 0 else ' right')
    z0 = 41.6 if forward else 7.0
    span = 2.95 if forward else 3.15
    sweep = -1.9 if forward else -3.6
    pivot = empty('Flap hinge | ' + label, (side * 4.16, 0, z0), col, root, .65)
    outline = ([(-1.55,6.4),(span,-.75),(span,-3.6),(-.15,-3.6)] if forward else
               [(-.22,7.3),(span,1.2),(span,-6.8),(-.22,-6.8)])
    polygon = [(x*side,z) for x,z in outline]
    thick = 0.20 if forward else 0.28
    verts = [(x, y, z) for y in (-thick / 2, thick / 2) for x, z in polygon]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if side < 0:
        faces = [face[::-1] for face in faces]
    for i,(x,z) in enumerate(polygon):
        x2,z2 = polygon[(i+1)%len(polygon)]
        beam('Flap | reinforced edge '+label, (x,0,z),(x2,0,z2),thick+.025,m['steel_dark'],col,pivot)
    for j in range(1,12):
        t = j/12
        start = Vector(polygon[0]).lerp(Vector(polygon[3]),t)
        end = Vector(polygon[1]).lerp(Vector(polygon[2]),t)
        beam('Flap | seam '+label, (start.x,-thick/2,start.y),
             (end.x,-thick/2,end.y),.023,m['black'],col,pivot)
    obj = mesh_object('Flap | ' + label, verts, faces, col,
                      [m['tiles'][1], m['steel'], m['steel_dark']], [0, 1, 2, 2, 0, 0], pivot)
    bevel = obj.modifiers.new('Flap edge radii', 'BEVEL')
    bevel.width = 0.09
    bevel.segments = 3
    cylinder('Flap hinge barrel | ' + label, (0, 0, 0), .24, 7, m['steel_dark'], col, pivot, 32)
    for y in (-0.72, 0.72):
        box('Flap hinge bracket | ' + label, (0, y, 0), (0.65, 0.18, 0.65), m['steel_dark'], col, pivot, 0.04)
    beam('Flap actuator | ' + label, (0, 0.65, -0.5), (side * span * 0.65, 0.65, sweep * 0.6),
         0.13, m['pipe'], col, pivot)
    pivot['side'] = side
    pivot['forward'] = forward
    return pivot


def build_catch_fittings(root, col, m):
    fittings = []
    for side, label in ((1, 'L'), (-1, 'R')):
        # The bottom of this plate is local Z=34; it meets the rail at world Z=106.5.
        plate = box('Catch fitting plate ' + label, (0, side * 4.90, 34.5), (1.85, 1.0, 1.0),
                    m['steel_dark'], col, root, 0.10)
        pin = cylinder('Catch fitting pin ' + label, (0, side * 5.12, 34.5), 0.34, 1.45,
                       m['steel_light'], col, root, 32, (math.pi / 2, 0, 0))
        box('Catch fitting reinforcement ' + label, (0, side * 4.48, 33.7), (2.5, 0.28, 0.38),
            m['steel_dark'], col, root, 0.05)
        for x in (-0.72, 0.72):
            beam('Catch lug gusset ' + label, (x, side * 4.02, 36.05), (x, side * 4.9, 34.85),
                 0.16, m['steel_dark'], col, root)
        contact = empty('Catch contact ' + label, (0, side * 4.90, 34.0), col, root, 0.35)
        contact['purpose'] = 'Bottom centre of catch plate; rail top at contact frame 313'
        fittings.append({'side': side, 'plate': plate, 'pin': pin, 'contact': contact})
    return fittings


def build_engine(root, col, m, index, position, vacuum=False):
    label = 'RVac' if vacuum else 'Raptor'
    engine = empty('Engine %02d | %s' % (index + 1, label), (*position[:2],4.4), col, root, 0.55)
    length = 4.4 if vacuum else 4.28
    exit_r = 1.38 if vacuum else .82
    profile = [(exit_r,-length),(exit_r*.98,-4.1),(exit_r*.88,-3.36),
               (exit_r*.64,-2.30),(.39,-1.35),(.38,-.85),(.53,-.42),(.54,.32)]
    wall = profile + [(r-.042,z) for r,z in reversed(profile)] + [profile[0]]
    bell = lathe('Engine %02d | bell' % (index+1), wall, m['engine'], col, engine, 48)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(bell.data)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if len(f.verts)>4],context='FACES')
    bm.to_mesh(bell.data)
    bm.free()
    for r,z in profile[:5]:
        curve('Engine %02d | bell jacket' % index,
              [(r*math.cos(a*math.pi/24),r*math.sin(a*math.pi/24),z+.025) for a in range(48)],
              .023,m['engine_inner'],col,engine,cyclic=True)
    cylinder('Engine %02d | powerhead' % (index + 1), (0, 0, 0.72), 0.64, 1.25,
             m['engine'], col, engine, 32)
    cylinder('Engine %02d | gimbal ring' % (index + 1), (0, 0, 0.05), 0.76, 0.20,
             m['steel_dark'], col, engine, 32)
    for k in range(4):
        a = 2 * math.pi * k / 4 + 0.3
        points = [(0.48 * math.cos(a), 0.48 * math.sin(a), 1.1),
                  (0.82 * math.cos(a), 0.82 * math.sin(a), 0.3),
                  (0.72 * math.cos(a), 0.72 * math.sin(a), -1.3)]
        curve('Engine %02d | feed line %d' % (index + 1, k), points, 0.075, m['pipe'], col, engine)
    flame = empty('Exhaust %02d | %s' % (index + 1, label), (0, 0, -length - 0.10), col, engine, 0.4)
    flame_length = 15.0 if not vacuum else 18.0
    outer_profile = [(.04,-flame_length),(1.45,-11),(1.71,-7),(1.14,-3),(.74,0)]
    lathe('Exhaust %02d | outer volume' % (index + 1), outer_profile, m['flame_outer'], col, flame, 32)
    lathe('Exhaust %02d | blue root' % (index + 1), [(0.38, 0.1), (0.48, -0.5), (0.30, -1.4)],
          m['flame_blue'], col, flame, 24)
    for k in range(5):
        z = -1.8 - k * 1.85
        r = 0.255 * (1.0 - k * 0.10)
        lathe('Exhaust %02d | shock diamond %d' % (index + 1, k),
              [(0.01, z + 0.55), (r, z), (0.01, z - 0.55)], m['flame_core'], col, flame, 16)
    light = point_light('Exhaust %02d | light' % (index + 1), (0, 0, -3.0),
                        (1.0, 0.25, 0.055), 0, col, flame, 3.0)
    if not vacuum:
        from exhaust import distortion
        distortion(flame, col, index)
    flame.scale = (0.001, 0.001, 0.001)
    return {'root': engine, 'flame': flame, 'light': light, 'vacuum': vacuum,
            'index': index, 'bell_length': length}


def build_engines(root, col, m):
    engines = []
    # Three centre sea-level Raptors are the only engines that fire in this film.
    for i, a in enumerate([math.pi / 2, math.pi / 2 + 2 * math.pi / 3, math.pi / 2 + 4 * math.pi / 3]):
        engines.append(build_engine(root, col, m, i, (1.32 * math.cos(a), 1.32 * math.sin(a), 0), False))
    for j, a in enumerate([math.pi / 6, math.pi / 6 + 2 * math.pi / 3, math.pi / 6 + 4 * math.pi / 3]):
        engines.append(build_engine(root, col, m, j + 3, (2.85 * math.cos(a), 2.85 * math.sin(a), 0), True))
    return engines


def optimize_flame_meshes(ship):
    """Join each plume's layered meshes so off engines can be excluded from rendering."""
    for engine in ship['engines']:
        flame = engine['flame']
        meshes = [child for child in flame.children if child.type == 'MESH' and not child.name.startswith('Thermal wake')]
        if not meshes:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        joined.name = 'Exhaust %02d | joined volumetric plume' % (engine['index'] + 1)
        engine['flame_mesh'] = joined


def build_ship(m):
    col = collection('01 STARSHIP | Ship 42')
    root = empty('SHIP_42_ROOT', (0, 0, 0), col, None, 5.0)
    root['vehicle'] = 'Starship upper stage / Ship 42 / Flight 15'
    root['length_m'] = 52.0
    root['diameter_m'] = 9.0
    root['units'] = 'metres'
    build_hull(root, col, m)
    build_tiles(root, col, m)
    flaps = [build_flap(root, col, m, side, forward) for forward in (True, False) for side in (1, -1)]
    fittings = build_catch_fittings(root, col, m)
    engines = build_engines(root, col, m)
    focus = empty('Ship focus | mid body', (0, 0, 26), col, root, 0.5)
    return {'root': root, 'collection': col, 'flaps': flaps, 'fittings': fittings,
            'engines': engines, 'focus': focus}
