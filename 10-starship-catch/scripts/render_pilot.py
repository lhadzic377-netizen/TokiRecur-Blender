"""Render a few small, real Cycles frames for visual and timing inspection."""
import bpy
import os
import sys
import time

ROOT = "/home/lukehadzic/starship-catch/"
scene = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.refresh_devices()
prefs.compute_device_type = 'HIP'
prefs.use_hiprt = True
for device in prefs.devices:
    device.use = device.type == 'HIP'
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 20
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.045
scene.cycles.adaptive_min_samples = 8
scene.cycles.max_bounces = 8
scene.cycles.glossy_bounces = 5
scene.cycles.transmission_bounces = 6
scene.cycles.volume_bounces = 1
scene.cycles.use_volume_guiding = False
scene.cycles.volume_biased = True
scene.cycles.volume_step_rate = 2.0
scene.cycles.volume_max_steps = 128
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.render.resolution_x = 640
scene.render.resolution_y = 360
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
scene.render.use_motion_blur = False
scene.render.use_persistent_data = True
frames = [int(x) for x in os.environ.get('PILOT_FRAMES', '73,145,313,420').split(',') if x]
for frame in frames:
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    scene.render.filepath = ROOT + 'preview/pilot-%04d.png' % frame
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print('PILOT_FRAME', frame, 'camera', scene.camera.name, 'seconds', round(time.time()-t0, 3),
          'bytes', os.path.getsize(scene.render.filepath), flush=True)
print('PILOT_COMPLETE', flush=True)
