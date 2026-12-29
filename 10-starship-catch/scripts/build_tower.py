"""Starbase-style 146 m launch tower and articulated chopstick catch arms."""
import math
from mathutils import Vector
import bpy
from scene_utils import collection, empty, box, cylinder, beam, curve, MeshBuilder


def rod(name, a, b, radius, mat, col, parent=None, vertices=20):
    a, b = Vector(a), Vector(b)
    delta = b - a
    obj = cylinder(name, (a + b) * 0.5, radius, delta.length, mat, col, parent, vertices)
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(delta.normalized())
    return obj


def build_static_tower(root, col, m):
    b = MeshBuilder()
    # Four main columns and an inner load-bearing frame.
    for x in (-4.0, 4.0):
        for y in (-4.0, 4.0):
            b.add_beam((x, y, 0), (x, y, 146), 0.62, 0)
    for x in (-1.8, 1.8):
        for y in (-1.8, 1.8):
            b.add_beam((x, y, 3), (x, y, 143), 0.26, 1)
    # Repeated belts and X bracing on all four faces.
    for level in range(0, 146, 6):
        z0, z1 = float(level), min(level + 6, 145.85)
        corners = [(-4,-4), (4,-4), (4,4), (-4,4)]
        for i in range(4):
            x0, y0 = corners[i]
            x1, y1 = corners[(i + 1) % 4]
            b.add_beam((x0,y0,z0), (x1,y1,z0), 0.30, 0)
            b.add_beam((x0,y0,z1), (x1,y1,z1), 0.30, 0)
            if z1 > z0:
                b.add_beam((x0,y0,z0), (x1,y1,z1), 0.22, 1)
                b.add_beam((x1,y1,z0), (x0,y0,z1), 0.22, 1)
                b.add_beam((x0,y0,(z0+z1)/2), (x1,y1,(z0+z1)/2), 0.16, 2)
        # Cross ties through the tower core.
        b.add_beam((-4,0,z0), (4,0,z0), 0.18, 1)
        b.add_beam((0,-4,z0), (0,4,z0), 0.18, 1)
    # Service platforms, grating, rails and toe boards.
    for z in (12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 144):
        b.add_box((0,0,z), (9.2,9.2,0.22), 1)
        for k in range(-4, 5):
            b.add_beam((k,-4.5,z+0.14), (k,4.5,z+0.14), 0.045, 0)
            b.add_beam((-4.5,k,z+0.14), (4.5,k,z+0.14), 0.045, 0)
        for x in (-4.6, 4.6):
            for y in (-4.6, -2.3, 0, 2.3, 4.6):
                b.add_beam((x,y,z), (x,y,z+1.15), 0.075, 0)
            b.add_beam((x,-4.6,z+1.15), (x,4.6,z+1.15), 0.09, 0)
            b.add_beam((x,-4.6,z+0.25), (x,4.6,z+0.25), 0.07, 2)
        for y in (-4.6, 4.6):
            for x in (-4.6, -2.3, 0, 2.3, 4.6):
                b.add_beam((x,y,z), (x,y,z+1.15), 0.075, 0)
            b.add_beam((-4.6,y,z+1.15), (4.6,y,z+1.15), 0.09, 0)
    # A full-height access ladder with individual rungs.
    for x in (-3.25, -2.55):
        b.add_beam((x,-4.58,1), (x,-4.58,145), 0.09, 0)
    for z in [1.5 + i * 1.25 for i in range(116)]:
        b.add_beam((-3.25,-4.60,z), (-2.55,-4.60,z), 0.065, 2)
    # Vertical cable trays and a few diagonal service conduits.
    for x, y in ((3.5,3.5), (3.15,3.5), (-3.5,3.5)):
        b.add_beam((x,y,2), (x,y,145), 0.11, 2)
    for z in (18, 54, 90, 126):
        b.add_beam((-4.2,-3.8,z), (-4.2,3.8,z+4), 0.10, 2)
    obj = b.finish('Tower | 146 m lattice, platforms, ladders and cable trays', col,
                   [m['tower'], m['tower_dark'], m['rust']], root)
    obj['height_m'] = 146.0
    obj['structure'] = 'Four columns, X bracing, service decks, railings, ladder and cable runs'
    services = MeshBuilder()
    for sign in (-1,1):
        for j in range(6):
            x = sign*(3.6-j*.24)
            rod('Tower | hoist line', (x,-3.85,2), (x,-3.85,144), .054, m['pipe'], col,root,12)
        for z in range(6,145,12):
            services.add_box((sign*3.6,-3.87,z), (1.7,.56,.35))
            for k in range(12):
                services.add_box((sign*2.5,-3.2+k*.52,z+k*.5), (1.5,.56,.1))
            services.add_beam((sign*1.8,-3.2,z+1),(sign*1.8,3,z+7),.065)
            services.add_beam((sign*2.5,-3.2,z-.2),(sign*2.5,3,z+5.8),.25)
    services.finish('Tower | access stairs and wire guides',col,[m['pipe']],root)
    rod('Tower | top mast', (0,0,146), (0,0,160), 0.20, m['tower_dark'], col, root)
    for z, length in ((148, 5.0), (152, 3.4), (156, 2.0)):
        b2 = MeshBuilder()
        b2.add_beam((-length/2,0,z), (length/2,0,z), 0.10, 0)
        b2.add_beam((0,-length/2,z), (0,length/2,z), 0.10, 0)
        b2.finish('Tower | mast crossarm %.0f' % z, col, [m['tower']], root)
    for x, y, z in ((3.8,0,141), (-3.8,0,141), (0,3.8,136)):
        cylinder('Tower | cable pulley', (x,y,z), 0.72, 0.28, m['tower_dark'], col, root, 32, (math.pi/2,0,0))
        cylinder('Tower | pulley hub', (x,y,z), 0.18, 0.42, m['rust'], col, root, 20, (math.pi/2,0,0))
    # Lower service arm and ship quick-disconnect arm, offset to the far side of the ship path.
    for z, length, label in ((30, 14, 'lower service arm'), (79, 12, 'ship quick disconnect arm')):
        bb = MeshBuilder()
        y = 5.8
        for dz in (-0.8, 0.8):
            for dy in (-0.55, 0.55):
                bb.add_beam((-4,y+dy,z+dz), (-4-length,y+dy,z+dz), 0.20, 0)
        for i in range(7):
            x0 = -4 - i * length / 7
            x1 = -4 - (i + 1) * length / 7
            bb.add_beam((x0,y-0.55,z-0.8), (x1,y+0.55,z+0.8), 0.13, 1)
            bb.add_beam((x0,y+0.55,z-0.8), (x1,y-0.55,z+0.8), 0.13, 1)
            bb.add_beam((x1,y-0.55,z-0.8), (x1,y+0.55,z+0.8), 0.16, 0)
        bb.finish('Tower | ' + label, col, [m['tower'], m['tower_dark']], root)
        rod('Tower | ' + label + ' hinge', (-4,y-1,z), (-4,y+1,z), 0.42, m['rust'], col, root)
        curve('Tower | ' + label + ' hose', [(-4-length,y,z), (-4-length-1,y,z-2), (-4-length-1,y+1,z-5)],
              0.13, m['rubber'], col, root)
    return obj


def build_arm(carriage, col, m, side):
    label = 'L' if side > 0 else 'R'
    pivot = empty('Chopstick arm ' + label + ' | pivot', (-4, side * 5.4, 0), col, carriage, 1.0)
    pivot['side'] = side
    pivot['closed_y'] = side * 5.4
    pivot['open_y'] = side * 11.0
    b = MeshBuilder()
    length = 22.5
    # Two parallel truss planes form a deep, readable arm silhouette.
    for y in (-0.68, 0.68):
        for z in (-1.05, 1.05):
            b.add_beam((0,y,z), (-length,y,z), 0.24, 0)
    for i in range(8):
        x0 = -i * length / 8
        x1 = -(i + 1) * length / 8
        for y in (-0.68, 0.68):
            b.add_beam((x0,y,-1.05), (x1,y,1.05), 0.15, 1)
            b.add_beam((x0,y,1.05), (x1,y,-1.05), 0.15, 1)
        b.add_beam((x1,-0.68,-1.05), (x1,0.68,-1.05), 0.18, 0)
        b.add_beam((x1,-0.68,1.05), (x1,0.68,1.05), 0.18, 0)
        b.add_beam((x1,-0.68,-1.05), (x1,-0.68,1.05), 0.14, 1)
        b.add_beam((x1,0.68,-1.05), (x1,0.68,1.05), 0.14, 1)
    # Both truss planes hang under the rail, outside the tiled hull.
    b.verts = [(x,y*.81,z*1.8-2.47) for x,y,z in b.verts]
    for i in range(9):
        x = -length*i/8
        b.add_box((x,side*.61,-.6),(.5,.24,.5),1)
        b.add_box((x,side*.61,-4.34),(.5,.24,.5),1)
    for z in (-1.25,-1.48,-3.95):
        b.add_beam((0,side*.8,z),(-length,side*.8,z),.09,1)
    rail_y = -side * 0.50
    b.add_box((-9.0, rail_y, -0.15), (11, 0.30, 0.30), 2)
    for x in range(-14,-3):
        b.add_box((x, rail_y, -0.37), (0.52, 0.48, 0.22), 3)
    b.add_box((-length, 0, -2.45), (0.42, 1.8, 4.2), 1)
    arm = b.finish('Chopstick arm ' + label + ' | truss, landing rail and bumpers', col,
                   [m['tower'], m['tower_dark'], m['steel_light'], m['rubber']], pivot)
    arm['contact_local'] = (-9.0, rail_y, 0.0)
    rod('Chopstick arm ' + label + ' | main hinge', (0,-1.25,0), (0,1.25,0), 0.48,
        m['rust'], col, pivot)
    # Hydraulic barrel and polished piston follow the arm as it swings.
    rod('Chopstick arm ' + label + ' | hydraulic barrel', (0.3,0,-1.8), (-4.8,0,-1.8), 0.28,
        m['tower_dark'], col, pivot)
    rod('Chopstick arm ' + label + ' | piston', (-4.8,0,-1.8), (-8.0,0,-1.8), 0.13,
        m['steel_light'], col, pivot)
    for x in (-2.0, -5.0, -11.5):
        cylinder('Chopstick arm ' + label + ' | cable pulley', (x,side*.72,-.85), 0.32, 0.20,
                 m['rust'], col, pivot, 24, (math.pi/2,0,0))
    curve('Chopstick arm ' + label + ' | hose', [(0,side*.9,-1.4), (-4,side*.9,-1.4), (-8,side*.9,-.8), (-19,side*.9,-.8)],
          0.075, m['rubber'], col, pivot)
    return {'side': side, 'pivot': pivot, 'mesh': arm, 'label': label}


def build_tower(m):
    col = collection('02 TOWER | Mechazilla and chopsticks')
    root = empty('TOWER_ROOT', (13, 0, 1), col, None, 6.0)
    root['height_m'] = 146.0
    root['mast_height_m'] = 160.0
    root['location_note'] = 'Tower centre is 13 m to the ship right; arm contact X=0, Y=+/-4.9, Z=106.5'
    build_static_tower(root, col, m)
    carriage = empty('CHOPSTICK_CARRIAGE', (0, 0, 105.5), col, root, 2.0)
    carriage['closed_z'] = 105.5
    b = MeshBuilder()
    for z in (-2.0, 2.0):
        for y in (-5.2, 5.2):
            b.add_beam((-5.4,y,z), (5.4,y,z), 0.38, 0)
        for x in (-5.4, 5.4):
            b.add_beam((x,-5.2,z), (x,5.2,z), 0.38, 0)
    for x in (-5.0, 5.0):
        for y in (-5.0, 5.0):
            b.add_beam((x,y,-2.4), (x,y,2.4), 0.32, 1)
            cylinder('Carriage | roller', (x,y,0), 0.62, 0.42, m['rust'], col, carriage, 28, (math.pi/2,0,0))
    for x in (-3.5, 0, 3.5):
        b.add_beam((x,-5.2,-2), (x,5.2,2), 0.20, 1)
        b.add_beam((x,5.2,-2), (x,-5.2,2), 0.20, 1)
    b.finish('Chopsticks | carriage frame and rollers', col, [m['tower'], m['tower_dark']], carriage)
    arms = [build_arm(carriage, col, m, side) for side in (1, -1)]
    return {'root': root, 'collection': col, 'carriage': carriage, 'arms': arms}
