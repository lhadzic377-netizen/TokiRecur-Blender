"""Render the four approved-checkpoint stills at native 4K and final sampling settings."""
import bpy
import os
import json
import time
import resource

ROOT = '/home/lukehadzic/starship-catch/'
OUT = ROOT + 'renders/stills/'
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
shots = [('A', 93, 'CAM A | wide marsh approach'),
         ('B', 153, 'CAM B | long lens ground'),
         ('C', 313, 'CAM C | aerial arm height'),
         ('D', 468, 'CAM D | hero pull-back')]
report_path = ROOT+'cache/checkpoint-stills.json'
report = json.load(open(report_path)) if os.path.isfile(report_path) else []
for shot, frame, camera_name in shots:
    exr = OUT + 'shot-%s-f%04d.exr' % (shot, frame)
    png = OUT + 'shot-%s-f%04d.png' % (shot, frame)
    if (any(r['frame']==frame for r in report) and os.path.isfile(exr) and os.path.isfile(png)
            and os.path.getsize(exr)>100000 and os.path.getsize(png)>10000):
        print('CHECKPOINT_SKIP_EXISTING', shot, exr, flush=True)
        continue
    scene.frame_set(frame)
    scene.camera = bpy.data.objects[camera_name]
    bpy.context.view_layer.update()
    scene.render.filepath = exr
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    elapsed = time.time() - t0
    # Save a display-referred review copy without rendering a second time.
    image = bpy.data.images.load(exr, check_existing=False)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    image.save_render(png, scene=scene)
    bpy.data.images.remove(image)
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '16'
    row = {'shot': shot, 'frame': frame, 'camera': camera_name, 'seconds': round(elapsed, 3),
           'samples_cap': 512, 'adaptive_threshold': .01, 'resolution': [3840, 2160],
           'exr': exr, 'png': png, 'exr_bytes': os.path.getsize(exr), 'png_bytes': os.path.getsize(png),
           'max_rss_mib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
    report = [r for r in report if r['shot'] != shot] + [row]
    with open(ROOT + 'cache/checkpoint-stills.json', 'w') as f:
        json.dump(report, f, indent=2)
    print('CHECKPOINT_STILL', row, flush=True)
print('CHECKPOINT_STILLS_DONE', flush=True)
