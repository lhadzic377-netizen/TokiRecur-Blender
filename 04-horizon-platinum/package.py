import bpy
from pathlib import Path
P=Path(__file__).parent
S=bpy.context.scene
assert bpy.app.background and S.name=='PLATINUM | Ocean stage'
assert 'PLATINUM | Final cut' not in bpy.data.scenes
s=bpy.data.scenes.new('PLATINUM | Final cut')
s.render.resolution_x=3840;s.render.resolution_y=2160;s.render.resolution_percentage=100
s.frame_start=1;s.frame_end=2016;s.render.fps=48
s.render.filepath='//cache/edit_';s.view_settings.view_transform='Standard'
s.render.use_sequencer=True;s.sync_mode='AUDIO_SYNC'
for m in S.timeline_markers:s.timeline_markers.new(m.name,frame=m.frame)
seq=s.sequence_editor_create()
seq.strips.new_movie('Platinum | 4K','//Platinum.mp4',4,1)
for track,name in enumerate(['Horizon','Score','Ocean and flight']):
    strip=seq.strips.new_sound(name,'//../'+name+'.wav',3-track,1)
    strip.mute=track>0
s.frame_set(1)
print([(s.name,s.frame_duration,s.mute) for s in seq.strips])
assert all(strip.frame_duration==2016 for strip in seq.strips)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Platinum.blend'),compress=True)
