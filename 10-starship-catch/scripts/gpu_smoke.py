"""Small, real Cycles HIP render used to validate this machine before scene work."""
import bpy
import os
import time
from mathutils import Vector

OUT = "/home/lukehadzic/starship-catch/cache/gpu-smoke.png"
scene = bpy.context.scene
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
prefs.compute_device_type = "HIP"
prefs.use_hiprt = True
for device in prefs.devices:
    device.use = device.type == "HIP"
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = 24
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.denoising_quality = "HIGH"
scene.render.resolution_x = 320
scene.render.resolution_y = 240
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = OUT
scene.render.film_transparent = False
scene.world.color = (0.08, 0.08, 0.08)
# A glossy floor makes the ray-traced reflection and shadow visible in the smoke image.
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -1.05))
plane = bpy.context.object
mat = bpy.data.materials.new("GPU smoke metal")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.12, 0.16, 0.20, 1)
bsdf.inputs["Metallic"].default_value = 0.85
bsdf.inputs["Roughness"].default_value = 0.22
plane.data.materials.append(mat)
# Frame the default cube and its reflection.
camera = scene.camera
camera.location = (6, -8, 5)
camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
scene.render.image_settings.color_mode = "RGBA"
t0 = time.time()
bpy.ops.render.render(write_still=True)
print("GPU_SMOKE_OK", OUT, "seconds", round(time.time() - t0, 3), "bytes", os.path.getsize(OUT), "device", scene.cycles.device, "hiprt", prefs.use_hiprt, flush=True)
