import bpy,sys,time
from pathlib import Path
P=Path(__file__).parent
s=bpy.context.scene
args=sys.argv[sys.argv.index('--')+1:]
s.render.resolution_percentage=int(args[0])
s.cycles.samples=int(args[1]);s.cycles.adaptive_min_samples=3
s.cycles.volume_step_rate=2.15
s.render.image_settings.color_depth='8'
s.render.filepath=str(P/(args[2]+'.png'))
start=time.perf_counter()
bpy.ops.render.render(write_still=True)
print('Elapsed',time.perf_counter()-start)
