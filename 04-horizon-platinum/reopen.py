import bpy,os,numpy as np,json
from pathlib import Path
p=Path(__file__).parent
s=bpy.data.scenes['PLATINUM | Ocean stage']
edit=bpy.context.scene
assert edit.name=='PLATINUM | Final cut' and len(edit.timeline_markers)==len(s.timeline_markers)==7
assert len(edit.sequence_editor.strips)==4
assert all(os.path.isfile(bpy.path.abspath(o.sound.filepath if o.type=='SOUND' else o.filepath)) and o.frame_duration==2016 for o in edit.sequence_editor.strips)
assert not any('Glacial ridges' in o.name or 'Alpine horizon' in o.name for o in s.objects)
assert len([o for o in s.objects if o.name.startswith('Chevron')])==9
assert len([o for o in s.objects if o.name.startswith('Parked')])==16
assert all(s.objects[name].instance_collection for name in ['Flank 1','Flank -1','B-2 Spirit | Center'])
assert s.objects['Ocean • animated waves'].modifiers[0].type=='OCEAN'
assert all(not ('Twin prop' in o.name or 'Propeller' in o.name) for o in s.objects)
assert len({o.instance_collection.name for o in s.objects if o.name.startswith('Chevron') or 'Spirit | Center' in o.name})==10
poses=np.load(p/'cache/motion.npy')
cam=np.load(p/'cache/views.npy')
keys=json.loads((p/'cache/roles.json').read_text())
deviations=[]
for n in [32,330,560,773,1001,1154,1300,1392,1535,1710,1870,1987]:
    s.frame_set(n+1)
    for i,(_,key) in enumerate(keys):
        mat=s.camera.matrix_world.inverted()@s.objects[key].matrix_world
        deviations.append(np.abs(np.array(mat)-cam[n]@poses[n,i]).max())
print('Compared',len(deviations),'max residual',max(deviations),'packed maps',len([i for i in bpy.data.images if i.packed_file]))
assert max(deviations)<.01
edit.frame_set(1393);edit.render.resolution_percentage=25
edit.render.filepath=str(p/'cache/linked.png')
bpy.ops.render.render(write_still=True)
