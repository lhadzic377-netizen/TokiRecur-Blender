"""Empty orbital pad, launch mount, tank farm and the Boca Chica coastal marsh."""
import math
import random
from mathutils import Vector
import bpy
from scene_utils import (collection, empty, mesh_object, box, cylinder, lathe, beam, curve,
                         text, area_light, point_light)


def terrain_height(x, y):
    base = 0.28 + 0.18 * math.sin(x * 0.045) + 0.14 * math.cos(y * 0.061) + 0.08 * math.sin((x + y) * 0.13)
    channel_a = math.exp(-((y - 0.18 * x - 12 * math.sin(x * 0.025)) / 7.0) ** 2)
    channel_b = math.exp(-((x + 0.35 * y - 42) / 10.0) ** 2)
    h = base - 1.65 * channel_a - 1.10 * channel_b
    # The Gulf lies beyond the marsh; the foreground remains low coastal scrub.
    if y > 65:
        h -= min(2.8, (y - 65) * 0.035)
    if y > 180:
        h = min(h, -1.4)
    r = math.sqrt((x - 4) ** 2 + y ** 2)
    if r < 39:
        h = 0.38
    elif r < 52:
        t = (r - 39) / 13
        h = h * t + 0.38 * (1 - t)
    if -470 < y < -170:
        h -= 1.45 * math.sin(math.pi*(y+470)/300) ** 2
    if (y>10 and -120<x<-65 and y<55) or (10<y<50 and 80<x<138):
        h = max(.28,h)
    return h


def ring_mesh(name, center, inner, outer, z0, z1, mat, col, parent=None, segments=96):
    verts = []
    for z in (z0, z1):
        for r in (inner, outer):
            for i in range(segments):
                a = 2 * math.pi * i / segments
                verts.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a), z))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces += [(i, j, segments + j, segments + i),
                  (2 * segments + i, 3 * segments + i, 3 * segments + j, 2 * segments + j),
                  (i, 2 * segments + i, 2 * segments + j, j),
                  (segments + i, segments + j, 3 * segments + j, 3 * segments + i)]
    obj = mesh_object(name, verts, faces, col, [mat], parent=parent, smooth=True)
    return obj


def build_terrain(root, col, m):
    # Dense cells around the pad, progressively larger cells toward the horizon.
    axis = [-650.0] + [-530.0 + 5*i for i in range(60)] + [-230.0 + 460.0 * i / 180 for i in range(181)] + [350.0, 500.0, 650.0]
    n = len(axis) - 1
    verts = [(x, y, terrain_height(x, y)) for y in axis for x in axis]
    faces = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    terrain = mesh_object('Site | tidal marsh terrain', verts, faces, col,
                          [m['terrain']], [0] * len(faces), root, True)
    water_mat = m['water']
    nt = water_mat.node_tree
    mat_out = nt.nodes.get('Material Output')
    mix = nt.nodes.new('ShaderNodeMixShader')
    fog = nt.nodes.new('ShaderNodeEmission')
    fog.inputs[0].default_value = (.95,.56,.32,1)
    fade = nt.nodes.new('ShaderNodeMapRange')
    fade.inputs['From Min'].default_value = 250
    fade.inputs['From Max'].default_value = 5600
    fade.interpolation_type = 'SMOOTHERSTEP'
    nt.links.new(nt.nodes.new('ShaderNodeCameraData').outputs['View Distance'],fade.inputs[0])
    nt.links.new(fade.outputs[0],mix.inputs[0])
    nt.links.new(nt.nodes.get('Principled BSDF').outputs[0],mix.inputs[1])
    nt.links.new(fog.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],mat_out.inputs['Surface'])
    water_verts = [(-18000,-18000,-.24),(18000,-18000,-.24),(18000,18000,-.24),(-18000,18000,-.24)]
    water = mesh_object('Site | Gulf and tidal water', water_verts, [(0,1,2,3)], col, [m['water']], parent=root)
    water['note'] = 'Water plane intersects carved terrain channels; no ocean simulation required for this shot'
    return terrain, water


def build_pad(root, col, m):
    box('Pad | reinforced concrete apron', (2, 0, 0.43), (43, 36, 0.86), m['concrete'], col, root, 0.18)
    # Expansion joints and stained strips make the large concrete surface legible.
    for x in range(-18, 25, 6):
        curve('Pad | expansion joint X', [(x,-17,0.875), (x,17,0.875)], 0.025, m['road'], col, root)
    for y in range(-15, 18, 6):
        curve('Pad | expansion joint Y', [(-19,y,0.875), (23,y,0.875)], 0.025, m['road'], col, root)
    # Empty launch mount: no booster is present anywhere below the ship.
    ring_mesh('Launch mount | upper steel ring', (0,0), 8.0, 10.8, 2.2, 2.75, m['tower_dark'], col, root)
    ring_mesh('Launch mount | lower ring', (0,0), 8.7, 10.1, 1.25, 1.55, m['tower'], col, root)
    for i in range(8):
        a = 2 * math.pi * i / 8
        x, y = 9.4 * math.cos(a), 9.4 * math.sin(a)
        beam('Launch mount | leg %d' % i, (x,y,0.88), (x,y,2.3), 0.58, m['tower'], col, root)
        beam('Launch mount | diagonal %d' % i, (x,y,1.0), (7.8*math.cos(a+0.35),7.8*math.sin(a+0.35),2.3),
             0.22, m['tower_dark'], col, root)
        box('Launch mount | hold-down clamp %d' % i, (8.1*math.cos(a),8.1*math.sin(a),2.95),
            (1.0,1.0,0.65), m['rust'], col, root, 0.08, (0,0,a))
    lathe('Launch mount | flame diverter', [(0.2,0.9), (7.8,0.9), (5.0,1.85), (0.2,1.85)],
          m['concrete'], col, root, 64, (0,0,0))
    for i in range(6):
        a = 2 * math.pi * i / 6
        curve('Launch mount | deluge pipe %d' % i,
              [(10.5*math.cos(a),10.5*math.sin(a),1.0), (12*math.cos(a),12*math.sin(a),1.0),
               (12*math.cos(a),12*math.sin(a),2.0)], 0.13, m['pipe'], col, root)
    # Roadway leading away from the pad.
    box('Site | service road', (-38, -23, 0.34), (70, 5.5, 0.18), m['road'], col, root)
    box('Site | tower access road', (26, 0, 0.34), (5.0, 70, 0.18), m['road'], col, root)


def build_tank_farm(root, col, m):
    for i, (x, y) in enumerate(((-34,24), (-44,24), (-34,36), (-44,36))):
        lathe('Tank farm | vertical cryogenic tank %d' % i,
              [(2.8,0.6), (2.8,10.8), (2.65,11.5), (2.1,12.2), (0.3,12.6)],
              m['steel_light'], col, root, 48, (x,y,0))
        cylinder('Tank farm | tank base %d' % i, (x,y,0.65), 3.15, 0.5, m['concrete'], col, root, 32)
        for z in (2.5, 5.5, 8.5):
            ring_mesh('Tank farm | tank band', (x,y), 2.82, 2.90, z, z+0.12, m['steel_dark'], col, root, 48)
        text('Tank farm | label %d' % i, 'LOX' if i % 2 == 0 else 'CH4', (x,y-2.86,7.0), 0.72,
             m['black'], col, root, (math.pi/2,0,0))
    for y in (24, 36):
        curve('Tank farm | main cryogenic line', [(-44,y-3.4,1.2), (-27,y-3.4,1.2), (-20,y-3.4,1.2), (-20,0,1.2)],
              0.18, m['pipe'], col, root)
    for x in (-48, -27):
        cylinder('Tank farm | horizontal reservoir', (x,45,2.0), 2.0, 9.0, m['steel'], col, root, 40, (0,math.pi/2,0))
    for x in (-50, -25):
        for y in (18, 43):
            beam('Tank farm | pipe support', (x,y,0.4), (x,y,2.0), 0.18, m['tower_dark'], col, root)


def build_floodlights(root, col, m):
    lights = []
    for i, (x, y) in enumerate(((-25,-22), (30,-19), (28,25), (-22,28))):
        cylinder('Floodlight | pole %d' % i, (x,y,9.0), 0.18, 18.0, m['tower_dark'], col, root, 20)
        box('Floodlight | crossbar %d' % i, (x,y,17.8), (4.0,0.25,0.25), m['tower'], col, root)
        for dx in (-1.4, 0, 1.4):
            box('Floodlight | lamp %d' % i, (x+dx,y,17.5), (0.85,0.45,0.55), m['steel_dark'], col, root, 0.06)
        light = area_light('Floodlight | practical %d' % i, (x,y,17.2), (0,0,4),
                           (1.0,0.83,0.60), 1800, 8.0, col)
        lights.append(light)
    return lights


def build_vegetation(root, col, m):
    rng = random.Random(123)
    verts, faces, indices = [], [], []
    for _ in range(5800):
        x, y = rng.uniform(-190,190), rng.uniform(-190,110)
        if _ > 1499:
            x,y = rng.uniform(-153,-62),rng.uniform(-494,-462)
        if math.sqrt((x-4)**2 + y**2) < 29 or terrain_height(x,y) < 0.10:
            continue
        z = terrain_height(x,y) + 0.02
        for blade in range(3):
            a = rng.random() * 2 * math.pi
            w = rng.uniform(0.08,0.18)
            h = rng.uniform(0.35,1.15)
            dx, dy = math.cos(a), math.sin(a)
            px, py = -dy * w, dx * w
            off = len(verts)
            verts.extend([(x-px,y-py,z), (x+px,y+py,z), (x+dx*0.18,y+dy*0.18,z+h)])
            faces.append((off,off+1,off+2))
            indices.append(0 if rng.random() < 0.78 else 1)
    mesh_object('Marsh | individual grass blades', verts, faces, col,
                [m['grass'],m['grass_light']], indices, root)
    # Low saltbush clumps in the foreground, kept out of the water and pad.
    for i in range(38):
        x, y = rng.uniform(-115,115), rng.uniform(-125,-28)
        if terrain_height(x,y) < 0.12:
            continue
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=(x,y,terrain_height(x,y)+0.55))
        obj = bpy.context.object
        obj.name = 'Marsh | saltbush %02d' % i
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        col.objects.link(obj)
        obj.parent = root
        obj.scale = (rng.uniform(0.6,1.5), rng.uniform(0.6,1.4), rng.uniform(0.45,0.95))
        obj.data.materials.append(m['shrub'])


def build_barrier_islands(root, col, m):
    import numpy as np
    from mathutils import noise
    # Tidal deltas get long branching channels instead of straight ridges at the horizon.
    n = 260
    ax = np.linspace(-1,1,n+1)
    xs = 4200 * ax
    ys = 135 + (ax+1)**1.65 * 940
    verts, faces = [], []
    for j,y in enumerate(ys):
        for i,x in enumerate(xs):
            nu = noise.fractal((x*.0017,y*.003,1.4),1,2.2,5)
            channels = math.sin(x*.012+y*.018+nu*3.9)
            edge = min(i,j,n-i,n-j)
            z = min(-.24+1.5*nu+.33*channels+.05,edge-.8)
            verts.append((x,y,z))
            if i and j:
                a = j*(n+1)+i
                faces.append((a-n-2,a-n-1,a,a-1))
    mesh_object('South Bay | tidal flats',verts,faces,col,[m['terrain']],parent=root,smooth=True)
def build_site(m):
    col = collection('04 SITE | Starbase coastal pad')
    root = empty('SITE_ROOT', (0,0,0), col, None, 8.0)
    terrain, water = build_terrain(root, col, m)
    build_pad(root, col, m)
    build_tank_farm(root, col, m)
    lights = build_floodlights(root, col, m)
    build_vegetation(root, col, m)
    build_barrier_islands(root, col, m)
    # A few distant low structures give the horizon a human scale without cluttering the catch.
    for i, (x,y,sx,sy,h) in enumerate(((-105,29,18,12,5), (-78,44,12,9,4), (95,18,22,12,6), (125,37,10,16,4))):
        box('Site | distant service building %d' % i, (x,y,h/2), (sx,sy,h), m['concrete'], col, root)
        box('Site | service roof', (x,y,h), (sx+.6,sy+.6,.28), m['pipe'], col, root)
        for bay in (-1,1):
            box('Site | roller door',(x+bay*sx*.24,y-sy*.5,h*.43),(sx*.32,.13,h*.76),m['tower_dark'],col,root)
    return {'root': root, 'collection': col, 'terrain': terrain, 'water': water, 'lights': lights}
