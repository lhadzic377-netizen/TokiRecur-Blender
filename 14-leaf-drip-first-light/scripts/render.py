"""blender.sh First_Light.blend --python render.py -- test PREFIX SAMPLES FRAME... | final DIR"""
import shutil
import sys
import time
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[1]
s = bpy.context.scene
assert s.name == 'First Light'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'HIP'
gpus = [d for d in prefs.get_devices_for_type('HIP') if d.type == 'HIP']
for d in prefs.devices:
    d.use = d.type == 'HIP'
s.cycles.device = 'GPU' if gpus else 'CPU'
s.cycles.denoising_use_gpu = bool(gpus)
print('Device', s.cycles.device, [d.name for d in gpus], flush=True)
args = sys.argv[sys.argv.index('--') + 1:]
if args[0] == 'final':
    out = Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    frames, name, suffix = range(1, 241), str(out / 'first_light'), 'png'
else:
    name, suffix = str(root / 'preview' / args[1]), 'jpg'
    s.cycles.samples = int(args[2])
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.file_format = 'JPEG'
    s.render.image_settings.quality = 96
    frames = [int(f) for f in args[3:]]
for f in frames:
    dest = Path(f'{name}_{f:04d}.{suffix}')
    if args[0] == 'final' and dest.exists():
        continue
    assert shutil.disk_usage(dest.parent).free > 900 * 1024 ** 2
    part = dest.with_name('part_' + dest.name)
    s.frame_set(f)
    s.render.filepath = str(part)
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    part.rename(dest)
    print(f'Frame {f} {time.monotonic() - start:.2f}s', flush=True)
