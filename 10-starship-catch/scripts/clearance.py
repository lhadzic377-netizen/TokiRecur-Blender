"""Check the evaluated ship surfaces against tower steel throughout the animation."""
import bpy
import numpy as np
import json
from mathutils.bvhtree import BVHTree
from pathlib import Path

sc = bpy.context.scene
sc.frame_set(313)
deps = bpy.context.evaluated_depsgraph_get()
root = bpy.data.objects['SHIP_42_ROOT']
base = np.array(root.matrix_world.inverted())
folder = Path('/home/lukehadzic/starship-catch/cache')


def geometry(o):
    evaluated = o.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    try:
        xyz = np.empty(len(mesh.vertices)*3, np.float32)
        mesh.vertices.foreach_get('co',xyz)
        faces = np.empty(len(mesh.loop_triangles)*3,np.int32)
        mesh.loop_triangles.foreach_get('vertices',faces)
        return np.column_stack((xyz.reshape(-1,3),np.ones(len(xyz)//3))),faces.reshape(-1,3)
    finally:
        evaluated.to_mesh_clear()


def group(objects, transform):
    points,faces = [],[]
    start = 0
    for obj in objects:
        p,t = geometry(obj)
        points.append(p @ (transform @ np.array(obj.matrix_world)).T)
        faces.append(t+start)
        start += len(p)
    return np.vstack(points),np.vstack(faces)


def surface(p,t):
    return BVHTree.FromPolygons(p[:,:3].tolist(), t.tolist(), all_triangles=True)


def solids(prefix):
    col = next(c for c in bpy.data.collections if c.name.startswith(prefix))
    return [o for o in col.objects if o.type in {'MESH','CURVE','FONT'} and not o.hide_render]


craft = [o for o in solids('01 STARSHIP') if not o.name.startswith('Exhaust')]
fixed = [o for o in craft if o.parent == root]
points,tri = group(fixed,base)
body = surface(points,tri)
moving = {}
for o in craft:
    if o.parent != root:
        moving.setdefault(o.parent,[]).append(o)
parts = [(o,*group(meshes,np.array(o.matrix_world.inverted()))) for o,meshes in moving.items()]
steel = solids('02 TOWER')
assembly = {}
for o in steel:
    assembly.setdefault(o.parent,[]).append(o)
groups = [(o,*group(meshes,np.array(o.matrix_world.inverted()))) for o,meshes in assembly.items()]
faults = []
separation = []
for f in range(1,481):
    sc.frame_set(f)
    inv = np.array(root.matrix_world.inverted())
    # Exclude tangential contact, allowing 0.05 mm for Blender float roundoff.
    inv[2,3] -= .00005
    for obj,p,t in groups:
        verts = p @ (inv @ np.array(obj.matrix_world)).T
        xyz = verts[t,:3]
        near = np.all(xyz.max(1) >= (-9,-6,-1),1) & np.all(xyz.min(1) <= (9,6,52),1)
        if not near.any():
            continue
        test = surface(verts,t[near])
        hits = body.overlap(test)
        if hits:
            faults.append((f,obj.name,'body',len(hits),verts[t[near][hits[0][1]],:3].mean(0).round(3).tolist()))
        for part,v,faces in parts:
            part_xyz = v @ (inv @ np.array(part.matrix_world)).T
            if surface(part_xyz,faces).overlap(test):
                faults.append((f,obj.name,part.name))
    if f>=301:
        for sign,side in [(1,'L'),(-1,'R')]:
            plate = bpy.data.objects['Catch fitting plate '+side]
            rail = bpy.data.objects['Chopstick arm '+side+' | truss, landing rail and bumpers']
            rail_height = max((rail.matrix_world @ rail.data.vertices[i].co).z
                              for face in rail.data.polygons if face.material_index == 2 for i in face.vertices)
            plate_bottom = min((plate.matrix_world @ v.co).z for v in plate.data.vertices)
            separation.append((f,side,plate_bottom-rail_height))

summary = dict(frames=480,ship_surfaces=len(craft),tower_surfaces=len(steel),
               overlaps=len(faults),examples=faults[:8],
               last_free_frame_gap_m=min(d for f,_,d in separation if f<313),
               worst_loaded_gap_m=max(abs(d) for f,_,d in separation if f>=313))
print(json.dumps(summary),flush=True)
(folder/'clearance.json').write_text(json.dumps(dict(summary=summary,positions=separation,faults=faults),indent=2))
assert not faults and summary['last_free_frame_gap_m']>0 and summary['worst_loaded_gap_m']<.00005
