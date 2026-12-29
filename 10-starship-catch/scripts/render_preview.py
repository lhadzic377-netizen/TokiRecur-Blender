"""Render every frame of the 20-second low-resolution motion preview; resumable by frame."""
import bpy
import os
import json
import time
import subprocess

ROOT = '/home/lukehadzic/starship-catch/'
OUT = ROOT + 'preview/frames/'
os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.refresh_devices()
prefs.compute_device_type = 'HIP'
prefs.use_hiprt = True
for device in prefs.devices:
    device.use = device.type == 'HIP'
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = int(os.environ.get('PREVIEW_SAMPLES', '16'))
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.035
scene.cycles.adaptive_min_samples = 8
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 5
scene.cycles.transmission_bounces = 6
scene.cycles.volume_bounces = 1
scene.cycles.use_volume_guiding = False
scene.cycles.volume_biased = True
scene.cycles.volume_step_rate = 2.0
scene.cycles.volume_max_steps = 128
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.render.resolution_x = int(os.environ.get('PREVIEW_WIDTH', '640'))
scene.render.resolution_y = int(os.environ.get('PREVIEW_HEIGHT', '360'))
scene.render.resolution_percentage = 100
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
start = int(os.environ.get('PREVIEW_START', '1'))
end = int(os.environ.get('PREVIEW_END', '480'))
t0 = time.time()
rendered = 0
for frame in range(start, end + 1):
    path = OUT + 'frame_%04d.png' % frame
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        continue
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    if frame == start or frame % 10 == 0:
        subprocess.run(['bash', ROOT+'scripts/disk_guard.sh'],check=True)
    scene.render.filepath = path+'.partial.png'
    frame_t0 = time.time()
    bpy.ops.render.render(write_still=True)
    os.replace(scene.render.filepath,path)
    rendered += 1
    if frame % 10 == 0 or frame == end:
        progress = {'frame': frame, 'end': end, 'rendered_this_run': rendered,
                    'elapsed_seconds': round(time.time() - t0, 2),
                    'last_frame_seconds': round(time.time() - frame_t0, 3),
                    'resolution': [scene.render.resolution_x, scene.render.resolution_y],
                    'samples': scene.cycles.samples}
        with open(ROOT + 'cache/preview-progress.json', 'w') as f:
            json.dump(progress, f, indent=2)
        print('PREVIEW_PROGRESS', progress, flush=True)
print('PREVIEW_RENDER_DONE', {'rendered_this_run': rendered, 'seconds': round(time.time()-t0, 3),
                              'resolution': [scene.render.resolution_x, scene.render.resolution_y],
                              'samples': scene.cycles.samples}, flush=True)
