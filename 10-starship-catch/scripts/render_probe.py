"""Measure a real frame with the final scene, camera, bounces and volume settings."""
import bpy
import os
import time
import resource

ROOT = '/home/lukehadzic/starship-catch/'
scene = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.refresh_devices()
prefs.compute_device_type = 'HIP'
prefs.use_hiprt = True
for device in prefs.devices:
    device.use = device.type == 'HIP'
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = int(os.environ.get('PROBE_SAMPLES', '32'))
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.denoising_quality = 'HIGH'
scene.cycles.max_bounces = 12
scene.cycles.diffuse_bounces = 6
scene.cycles.glossy_bounces = 8
scene.cycles.transmission_bounces = 12
scene.cycles.volume_bounces = 2
scene.cycles.use_volume_guiding = False
scene.cycles.volume_biased = True
scene.cycles.volume_step_rate = 2.0
scene.cycles.volume_max_steps = 128
scene.render.resolution_x = int(os.environ.get('PROBE_WIDTH', '3840'))
scene.render.resolution_y = int(os.environ.get('PROBE_HEIGHT', '2160'))
scene.render.resolution_percentage = 100
scene.render.use_motion_blur = os.environ.get('PROBE_MOTION', '1') == '1'
scene.render.motion_blur_shutter = 0.5
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
scene.render.use_persistent_data = True
frame = int(os.environ.get('PROBE_FRAME', '145'))
scene.frame_set(frame)
scene.render.filepath = ROOT + 'preview/probe-%dx%d-f%04d-s%03d.png' % (
    scene.render.resolution_x, scene.render.resolution_y, frame, scene.cycles.samples)
t0 = time.time()
bpy.ops.render.render(write_still=True)
elapsed = time.time() - t0
print('PROBE_RESULT', {'frame': frame, 'resolution': [scene.render.resolution_x, scene.render.resolution_y],
                       'samples': scene.cycles.samples, 'seconds': round(elapsed, 3),
                       'max_rss_mib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                       'bytes': os.path.getsize(scene.render.filepath), 'camera': scene.camera.name}, flush=True)
