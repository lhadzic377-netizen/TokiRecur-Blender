import bpy,sys,time
from pathlib import Path
P=Path(__file__).parent
a=sys.argv[sys.argv.index('--')+1:]
s=bpy.context.scene
s.render.resolution_percentage=int(a[0])
s.cycles.samples=int(a[1]);s.cycles.adaptive_min_samples=min(s.cycles.samples,5)
s.render.image_settings.color_depth='8'
s.render.filepath=str(P/(a[2]+'.png'))
if 'close' in a:s.camera=next(o for o in s.objects if o.name.startswith('02 • Operator'))
start=time.perf_counter()
bpy.ops.render.render(write_still=True)
print('Elapsed',time.perf_counter()-start)
