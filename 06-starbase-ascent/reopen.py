from pathlib import Path
import bpy,os,numpy as np
p=Path(__file__).parent
s=bpy.data.scenes['ASCENT | Launch stage'];edit=bpy.context.scene
assert edit.name=='ASCENT | Finished film' and s.frame_end==edit.frame_end==960
assert len(edit.sequence_editor.strips)==2
for item in edit.sequence_editor.strips:
    f=bpy.path.abspath(item.sound.filepath if item.type=='SOUND' else item.filepath)
    print(item.name,f)
    assert os.path.isfile(f)
assert all(v.packed_file for v in bpy.data.volumes)
keys=np.load(p/'cache/keys.npy')
for n in (0,92,194,361,578,693,812,959):
    s.frame_set(n+1)
    assert abs(s.objects['Launch stack | master'].location.z-keys[n,0])<.001
    assert np.allclose(s.objects['GroundCloud'].scale[:],keys[n,2:5])
    assert abs(s.camera.data.shift_y-(keys[n,7]-s.camera.location.z)/keys[n,5])<.0001
print('Stack, smoke and camera match at 8 checkpoints.')
edit.frame_set(361);edit.render.resolution_percentage=25;edit.render.filepath=str(p/'cache/edit.png')
bpy.ops.render.render(write_still=True)
