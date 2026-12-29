import bpy,time,sys
from pathlib import Path
P=Path(__file__).parent
s=bpy.context.scene
assert s.render.engine=='CYCLES'
assert len(bpy.data.volumes)==2 and all(v.packed_file for v in bpy.data.volumes)
assert len([i for i in bpy.data.images if i.packed_file and tuple(i.size)==(4096,4096)])==2
assert not bpy.utils.blend_paths(absolute=True,packed=False)
args=sys.argv[sys.argv.index('--')+1:]
if 'vertical' in args:
    s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name.startswith('02 |'))
    s.render.resolution_x,s.render.resolution_y=2160,3840
    s.render.filepath=str(P/'Liftoff-Portrait.png')
else:s.render.filepath=str(P/'Liftoff.png')
if 'pilot' in args:
    s.render.resolution_percentage=34;s.cycles.samples=12;s.cycles.adaptive_min_samples=5
    s.render.filepath=str(P/'VerticalProof.png')
    s.render.image_settings.color_depth='8'
print(s.camera.name,s.render.filepath,s.cycles.samples,s.render.engine,'packed assets verified',flush=True)
start=time.perf_counter()
bpy.ops.render.render(write_still=True)
print('Elapsed',round(time.perf_counter()-start,1))
