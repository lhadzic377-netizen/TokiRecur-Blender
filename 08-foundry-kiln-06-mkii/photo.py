import bpy,time,sys
from pathlib import Path
p=Path(__file__).parent
s=bpy.context.scene
assert s.render.engine=='CYCLES' and s.render.image_settings.color_depth=='16'
assert not bpy.utils.blend_paths(absolute=True,packed=False)
if 'detail' in sys.argv:
    s.camera=next(o for o in s.objects if o.name.startswith('02 • Operator'))
    s.render.resolution_x=2560;s.render.resolution_y=2560;s.cycles.samples=88
    s.render.filepath=str(p/'Kiln-06-II-Detail.png')
else:s.render.filepath=str(p/'Kiln-06-II.png')
print(s.camera.name,s.cycles.samples,s.render.resolution_x,s.render.resolution_y,flush=True)
t=time.perf_counter()
bpy.ops.render.render(write_still=True)
print('Elapsed',time.perf_counter()-t,flush=True)
