from pathlib import Path
import sys, shutil, time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
s=bpy.context.scene
settings=s.render
assert s.name.startswith('ASTRA') and (settings.resolution_x,settings.resolution_y,settings.resolution_percentage)==(1920,1080,100)
mode=sys.argv[sys.argv.index('--')+1:]
s.cycles.device=device()
if mode[0]=='preview':
    s.cycles.samples=int(mode[2])
    frames=list(map(int,mode[3:]))
    prefix=ROOT/'preview'/mode[1]
else:
    assert mode[0]=='final'
    frames=range(1,N+1)
    prefix=ROOT/'frames'/'astra'
for f in frames:
    fn=Path(f'{prefix}_{f:04d}.jpg')
    if fn.exists() and mode[0]=='final':
        with fn.open('rb') as fh:
            fh.seek(-2,2)
            if fh.read()==b'\xff\xd9': continue
    assert shutil.disk_usage(ROOT).free>900*1024**2
    s.frame_set(f)
    settings.filepath=str(fn)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print(f'FRAME {f}: {time.monotonic()-start:.2f}s',flush=True)
