"""Renders the full spin: blender -b stormbreaker.blend --python render.py

Frames already on disk are skipped, so an interrupted render can be restarted.
"""
import os
import sys

import bpy

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from gpu_setup import use_gpu  # noqa: E402

use_gpu()
scene = bpy.context.scene
scene.render.filepath = os.path.join(os.path.dirname(here), "frames", "frame_####")
scene.render.use_overwrite = False
bpy.ops.render.render(animation=True)
print("RENDER COMPLETE", flush=True)
