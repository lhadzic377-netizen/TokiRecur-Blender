"""Resumable final 4K EXR renderer. Do not run before checkpoint approval."""
import bpy
import os
import json
import time
import shutil
import resource
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).parent))
from verify_frame import inspect_frame

ROOT = '/home/lukehadzic/starship-catch/'
OUT = ROOT + 'renders/frames/'
os.makedirs(OUT, exist_ok=True)

def project_bytes():
    total = 0
    for base, dirs, files in os.walk(ROOT):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except FileNotFoundError:
                pass
    return total

scene = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.refresh_devices()
prefs.compute_device_type = 'HIP'
prefs.use_hiprt = True
for device in prefs.devices:
    device.use = device.type == 'HIP'
if not prefs.use_hiprt or not any(d.type=='HIP' and d.use for d in prefs.devices):
    raise RuntimeError('HIPRT not available; no silent CPU fallback')
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 512
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.01
scene.cycles.adaptive_min_samples = 32
scene.cycles.max_bounces = 12
scene.cycles.diffuse_bounces = 6
scene.cycles.glossy_bounces = 8
scene.cycles.transmission_bounces = 12
scene.cycles.volume_bounces = 2
scene.cycles.use_volume_guiding = False
scene.cycles.volume_biased = True
scene.cycles.volume_step_rate = 2.0
scene.cycles.volume_max_steps = 128
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_quality = 'HIGH'
try:
    scene.cycles.denoising_prefilter = 'ACCURATE'
except Exception:
    pass
scene.render.resolution_x = 3840
scene.render.resolution_y = 2160
scene.render.resolution_percentage = 100
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '16'
try:
    scene.render.image_settings.exr_codec = 'ZIP'
except Exception:
    pass
start = int(os.environ.get('FINAL_START', '1'))
end = int(os.environ.get('FINAL_END', '480'))
t0 = time.time()
rendered = 0
stills = {row['frame']:row for row in json.load(open(ROOT+'cache/checkpoint-stills.json'))}
for frame in range(start, end + 1):
    used = project_bytes()
    if used + 80_000_000 > 35_000_000_000:
        raise RuntimeError('Insufficient room for another EXR under the project cap')
    free = shutil.disk_usage(ROOT).free
    if free < 15 * 1024 ** 3 + 80_000_000:
        raise RuntimeError('Free disk below the approved 15 GB floor: %d bytes' % free)
    path = OUT + 'frame_%04d.exr' % frame
    if os.path.exists(path):
        inspect_frame(path)
        continue
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    expected = 'A' if frame < 121 else 'B' if frame < 229 else 'C' if frame < 361 else 'D'
    if not scene.camera.name.startswith('CAM '+expected+' |'):
        raise ValueError(f'Camera cut mismatch at {frame}: {scene.camera.name}')
    scene.render.filepath = path+'.partial.exr'
    frame_t0 = time.time()
    if frame in stills:
        row = stills[frame]
        if (row['camera'] != scene.camera.name or row['samples_cap'] != scene.cycles.samples
                or abs(row['adaptive_threshold']-scene.cycles.adaptive_threshold)>1e-6):
            raise ValueError('Checkpoint camera or quality settings changed')
        shutil.copyfile(row['exr'],scene.render.filepath)
    else:
        bpy.ops.render.render(write_still=True)
        rendered += 1
    mean = inspect_frame(scene.render.filepath)
    os.replace(scene.render.filepath,path)
    progress = {'frame': frame, 'end': end, 'rendered_this_run': rendered,
                'source':'checkpoint' if frame in stills else 'render', 'camera':scene.camera.name,
                'mean_luminance':mean,
                'elapsed_seconds': round(time.time() - t0, 2),
                'last_frame_seconds': round(time.time() - frame_t0, 3),
                'free_bytes': shutil.disk_usage(ROOT).free,
                'max_rss_mib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
    with open(ROOT + 'cache/final-progress.tmp', 'w') as f:
        json.dump(progress, f, indent=2)
    os.replace(ROOT+'cache/final-progress.tmp', ROOT+'cache/final-progress.json')
    if frame % 10 == 0 or frame == end:
        print('FINAL_PROGRESS', progress, flush=True)
print('FINAL_RENDER_DONE', {'rendered_this_run': rendered, 'seconds': round(time.time()-t0, 3)}, flush=True)
