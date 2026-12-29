import bpy,sys,time,shutil
from pathlib import Path
d=Path(__file__).resolve().parents[1]
s=bpy.context.scene
assert s.name=='After Rain'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='HIP'
devices=prefs.get_devices_for_type('HIP')
for dev in devices: dev.use=dev.type=='HIP'
s.cycles.device='GPU' if any(dev.use for dev in devices) else 'CPU'
print('Device',s.cycles.device,[dev.name for dev in devices if dev.use],flush=True)
args=sys.argv[sys.argv.index('--')+1:]
if args[0]=='final':
    prefix=d/'frames'/'rain'
    frames=range(1,241)
else:
    prefix=d/'preview'/args[0]
    s.cycles.samples=int(args[1])
    frames=list(map(int,args[2:]))
for f in frames:
    dest=Path(f'{prefix}_{f:04d}.jpg')
    if args[0]=='final' and dest.exists():
        with dest.open('rb') as fh:
            fh.seek(-2,2)
            if fh.read()==b'\xff\xd9':continue
    assert shutil.disk_usage(d).free>900*1024**2
    s.frame_set(f)
    s.render.filepath=str(dest)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print(f'Frame {f} took {time.monotonic()-start:.2f}s',flush=True)
