import bpy
from pathlib import Path
P=Path(__file__).parent
S=bpy.context.scene
assert bpy.data.filepath==str(P/'Arena.blend') and not bpy.data.is_dirty and S.name=='ARENA | 25 aircraft'
edit=bpy.data.scenes.new('ARENA | Full show')
edit.render.resolution_x=3840;edit.render.resolution_y=2160;edit.render.resolution_percentage=100
edit.frame_start=1;edit.frame_end=S.frame_end;edit.render.fps=48
edit.render.filepath='//cache/edit_';edit.view_settings.view_transform='Standard'
edit.render.use_sequencer=True;edit.sync_mode='AUDIO_SYNC'
for m in S.timeline_markers:edit.timeline_markers.new(m.name,frame=m.frame)
seq=edit.sequence_editor_create()
seq.strips.new_movie('Arena • master','//Arena.mp4',4,1)
for n,label in enumerate(['Arena','The Great Arena','Jets']):
    s=seq.strips.new_sound(label,'//'+label+'.wav',3-n,1)
    s.mute=n>0
edit.frame_set(1)
print([(s.name,s.frame_duration,s.mute) for s in seq.strips])
assert all(s.frame_duration==S.frame_end for s in seq.strips)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Arena.blend'),compress=True)
