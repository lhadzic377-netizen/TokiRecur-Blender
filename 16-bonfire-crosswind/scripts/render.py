from pathlib import Path
import bpy,sys,time
root=Path(__file__).resolve().parents[1]
sc=bpy.context.scene
assert sc.name=='Crosswind'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='HIP'
devs=prefs.get_devices_for_type('HIP')
for dev in devs:dev.use=dev.type=='HIP'
assert any(dev.use for dev in devs)
print('Cycles', [dev.name for dev in devs if dev.use],flush=True)
sc.cycles.device='GPU'
args=sys.argv[sys.argv.index('--')+1:]
sc.cycles.samples=int(args[1])
for f in map(int,args[2:]):
    start=time.monotonic()
    sc.frame_set(f)
    sc.render.filepath=str(root/'preview'/f'{args[0]}_{f:03d}.png')
    bpy.ops.render.render(write_still=True)
    print(f'{f}: {time.monotonic()-start:.2f}s',flush=True)
