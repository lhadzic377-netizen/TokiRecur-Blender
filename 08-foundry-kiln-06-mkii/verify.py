import bpy,math
from pathlib import Path
from mathutils import Vector
from collections import Counter
p=Path(__file__).parent
s=bpy.context.scene
solo=bpy.data.filepath.endswith('-Model.blend')
coll=next(c for c in s.collection.children if c.name.startswith('KILN'))
parts=list(coll.all_objects)
counts=Counter(o.type for o in parts)
print(s.name,counts)
assert counts['EMPTY']==19
if solo:
    assert not s.camera and not bpy.data.cameras and not bpy.data.lights and len(s.objects)==len(parts)
assert len([im for im in bpy.data.images if im.packed_file and im.size[0]==4096])==(3 if solo else 5)
assert not bpy.utils.blend_paths(absolute=True,packed=False)
assert all(o.active_material for o in parts if o.type!='EMPTY')
root=next(o for o in parts if o.parent is None)
assert len(root.children_recursive)==len(parts)-1
deps=bpy.context.evaluated_depsgraph_get()
triangles=0
bounds=[]
for o in parts:
    if o.type=='EMPTY':continue
    e=o.evaluated_get(deps)
    coords=[e.matrix_world@Vector(v) for v in e.bound_box]
    assert all(math.isfinite(x) for xyz in coords for x in xyz)
    bounds.extend(coords)
    if o.type=='MESH':
        triangles+=len(e.data.loop_triangles)
    else:
        temp=e.to_mesh()
        triangles+=len(temp.loop_triangles)
        e.to_mesh_clear()
print('Evaluated triangles',triangles,'height',max(v.z for v in bounds)-min(v.z for v in bounds))
assert triangles>1500000
arm=next(o for o in parts if 'Elbow ram' in o.name and o.type=='EMPTY')
hand=next(o for o in arm.children if o.type=='EMPTY')
w=hand.matrix_world.translation.copy()
arm.rotation_euler.x+=.15
bpy.context.view_layer.update()
assert (hand.matrix_world.translation-w).length>.1
print('Parenting and elbow motion OK')
