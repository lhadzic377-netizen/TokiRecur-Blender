from pathlib import Path
import bpy, sys, math, time
from mathutils import Vector
p=Path(__file__).parent
s=bpy.context.scene
args=sys.argv[sys.argv.index('--')+1:]
cam=s.camera
s.render.film_transparent=True
s.render.use_compositing=False
s.render.image_settings.file_format='OPEN_EXR'
s.render.image_settings.color_mode='RGBA'
s.render.image_settings.color_depth='16'
s.render.image_settings.exr_codec='ZIP'
s.cycles.samples=40
s.cycles.adaptive_threshold=.016
s.cycles.adaptive_min_samples=6
s.cycles.use_denoising=True
s.cycles.max_bounces=4
s.cycles.glossy_bounces=2
s.cycles.transparent_max_bounces=6
for name in args:
    start=time.perf_counter()
    rocket='Stack' in name
    hot='Fire' in name
    test='Test' in name
    for c in s.collection.children:
        idx=int(c.name[:2])
        c.hide_render=idx not in ((1,2,3,11) if rocket else (4,5,6,7,8,11))
    for o in s.objects:
        if o.type=='LIGHT' and o.data.type=='POINT':
            o.hide_render=not hot
    s.objects['Launch stack | master'].location.z=49
    pos=Vector((166.,-712.,14.6))
    look=Vector((0.,0.,pos.z))
    cam.location=pos;cam.rotation_euler=(look-pos).to_track_quat('-Z','Y').to_euler()
    width=48. if rocket else 419.
    cam.data.lens=(look-pos).length*36/width
    cam.data.shift_y=((109.7 if rocket else 85.4)-pos.z)/width
    s.render.resolution_x=1152 if rocket else 4608
    s.render.resolution_y=3456 if rocket else 2592
    s.render.resolution_percentage=35 if test else 100
    if test:s.cycles.samples=8
    s.render.filepath=str(p/'cache'/(name+'.exr'))
    bpy.ops.render.render(write_still=True)
    print(name,time.perf_counter()-start,flush=True)
