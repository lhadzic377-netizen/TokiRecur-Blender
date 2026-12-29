"""Background preview renders of the saved scene.

blender -b stormbreaker.blend --python preview.py -- <prefix> <percent> <samples> <frame,...>
"""
import sys
import time

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
prefix, percent, samples, frames = args[0], int(args[1]), int(args[2]), [int(f) for f in args[3].split(",")]

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from gpu_setup import use_gpu  # noqa: E402

use_gpu()
scene = bpy.context.scene
scene.render.resolution_percentage = percent
scene.cycles.samples = samples
# Optional close-up: cam=x,y,z,tx,ty,tz,lens  and nofx to hide lightning and aura.
for extra in args[4:]:
    if extra.startswith("cam="):
        x, y, z, tx, ty, tz, lens = map(float, extra[4:].split(","))
        cam = scene.camera
        cam.location = (x, y, z)
        cam.rotation_euler = (Vector((tx, ty, tz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        cam.data.dof.use_dof = False
    if extra == "nofx":
        for name in ("Sky_Bolts", "Head_Arcs", "Aura_Volume"):
            scene.objects[name].hide_render = True
for frame in frames:
    scene.frame_set(frame)
    scene.render.filepath = f"{prefix}{frame:04d}.jpg"
    started = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"TIMING frame {frame} {percent}% {samples}spp {time.time() - started:.1f}s", flush=True)
