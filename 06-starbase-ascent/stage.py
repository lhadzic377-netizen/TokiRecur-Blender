import bpy, numpy as np
from pathlib import Path
from mathutils import Vector
from math import sin,cos
P=Path(__file__).parent
assert bpy.app.background and bpy.data.filepath==str(P.parent/'Starbase.blend')
s=bpy.context.scene
keyframes=np.load(P/'cache/keys.npy')
assert not (P/'Ascent.blend').exists()
s.name='ASCENT | Launch stage'
s.render.fps=48;s.render.fps_base=1.;s.frame_start=1;s.frame_end=len(keyframes)
s.render.filepath='//cache/launch_'
s.timeline_markers.clear()
beats=[(0,'Pad'),(1.76,'Ignition'),(3.72,'Liftoff'),(4.72,'Lagoon wide'),(7.5,'Clear of tower'),(12.4,'Tracking lens'),(16.3,'Climb')]
for t,name in beats:s.timeline_markers.new(name,frame=int(np.ceil(t*48))+1)
cam=s.camera
cam.rotation_euler=(Vector((0,0,cam.location.z))-cam.location).to_track_quat('-Z','Y').to_euler()
distance=cam.location.xy.length
stack=s.objects['Launch stack | master']
cloud=s.objects['GroundCloud']
vent=s.objects['Venting']
flame=bpy.data.objects.new('Incandescent plume | animated',None)
collection=next(c for c in s.collection.children if c.name.startswith('09 '))
collection.objects.link(flame)
for obj in list(collection.objects):
    if obj!=flame:obj.parent=flame
points=[(o,o.data.energy,o.location.copy()) for o in s.objects if o.type=='LIGHT' and o.data.type=='POINT']
for i,(height,power,sx,sy,sz,width,cx,cy) in enumerate(keyframes,1):
    t=(i-1)/48
    stack.location.z=height
    stack.keyframe_insert(data_path='location',frame=i)
    cam.data.lens=distance*36/width
    cam.data.shift_y=(cy-cam.location.z)/width
    cam.data.shift_x=cx/width
    for prop in ('lens','shift_x','shift_y'):cam.data.keyframe_insert(data_path=prop,frame=i)
    cloud.scale=(sx,sy,sz)
    cloud.location=(max(t-4,0)*.37,0,0)
    vent.location.z=height-49
    for o in (cloud,vent):
        o.keyframe_insert(data_path='location',frame=i)
    cloud.keyframe_insert(data_path='scale',frame=i)
    flame.scale=(.948+.037*sin(t*27.29),.977+.036*cos(t*16.38),min(131.,22.+.623*height)/43.4)
    flame.location.z=height-49.24*flame.scale.z
    flame.rotation_euler.z=.39*t+.042*sin(t*7.21)
    for attr in ('location','scale','rotation_euler'):flame.keyframe_insert(data_path=attr,frame=i)
    for o,energy,loc in points:
        follows=o.name.startswith('Flame spill') or (o.name.startswith('Ignition') and loc.z>=33)
        o.data.energy=energy*power*(1. if follows else np.clip((155.-height)/96.,0.,1.))
        o.data.keyframe_insert(data_path='energy',frame=i)
        if follows:
            o.location.z=loc.z+height-49
            o.keyframe_insert(data_path='location',frame=i)
for o in collection.objects:
    if o.type!='MESH':continue
    for n,hide in [(1,True),(86,False)]:
        o.hide_render=hide;o.hide_viewport=hide
        for attr in ('hide_render','hide_viewport'):o.keyframe_insert(data_path=attr,frame=n)
for m in bpy.data.materials:
    if not m.name.startswith('Plume |'):continue
    nt=m.node_tree
    nd=next(x for x in nt.nodes if x.type=='TEX_NOISE')
    nd.noise_dimensions='4D'
    for n in range(1,len(keyframes)+1,6):
        nd.inputs['W'].default_value=n/38.
        nd.inputs['W'].keyframe_insert(data_path='default_value',frame=n)
s['Art direction']='Animated Blender launch stage. Use ASCENT | Finished film for the graded GPU volume and optical pass.'
s.frame_set(361)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.overlay.show_overlays=False
s.sync_mode='AUDIO_SYNC'
edit=bpy.data.scenes.new('ASCENT | Finished film')
edit.render.resolution_x=3840;edit.render.resolution_y=2160
edit.render.resolution_percentage=100;edit.render.fps=48
edit.frame_start=1;edit.frame_end=len(keyframes)
edit.render.filepath='//cache/edit_';edit.render.use_sequencer=True
edit.view_settings.view_transform='Standard'
edit.sync_mode='AUDIO_SYNC'
seq=edit.sequence_editor_create()
v=seq.strips.new_movie('Ascent • 4K',''+str(P/'Ascent.mp4'),2,1)
a=seq.strips.new_sound('Launch stereo',str(P/'Ascent.wav'),1,1)
for marker in s.timeline_markers:edit.timeline_markers.new(marker.name,frame=marker.frame)
edit.frame_set(1)
assert v.frame_duration==a.frame_duration==960
assert all(v.packed_file for v in bpy.data.volumes)
print(s.name,edit.name,len(s.objects),s.frame_end,v.frame_duration)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Ascent.blend'),compress=True,relative_remap=True)
