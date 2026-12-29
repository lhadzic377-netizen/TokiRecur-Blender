from pathlib import Path
import numpy as np,bpy,os
P=Path(__file__).parent
edit=bpy.context.scene
s=bpy.data.scenes['ARENA | 25 aircraft']
assert edit.name=='ARENA | Full show'
assert len(edit.timeline_markers)==15 and len(edit.sequence_editor.strips)==4
assert all(os.path.isfile(bpy.path.abspath(o.sound.filepath if o.type=='SOUND' else o.filepath)) for o in edit.sequence_editor.strips)
assert len([i for i in bpy.data.images if i.packed_file and tuple(i.size)==(4096,4096)])==10
fleet=[o for o in s.objects if 'seat' in o]
assert sorted(o['seat'] for o in fleet)==list(range(25))
A=np.load(P/'cache/planes.npy')
cam=np.linalg.inv(np.load(P/'cache/views.npy'))
assert s.frame_end==edit.frame_end==len(A)
checks=[]
for t in [6,14,28,36,43,57,62,74,81,89,97,101,106,110,115,121,125,131,141,151,163]:
    n=t*48
    s.frame_set(n+1)
    active=[o for o in fleet if not o.hide_render]
    assert len(active)==(25 if 87.625<=t<126.0417 else 5)
    checks.extend(float(np.max(abs(np.array(o.matrix_world)-A[n,o['seat']]))) for o in active)
    checks.append(float(np.max(abs(np.array(s.camera.matrix_world)-cam[n]))))
print('Pose checks',len(checks),'worst error',max(checks))
assert max(checks)<.005
edit.frame_set(101*48+1)
edit.render.resolution_percentage=25
edit.render.filepath=str(P/'cache/linked.png')
bpy.ops.render.render(write_still=True)
