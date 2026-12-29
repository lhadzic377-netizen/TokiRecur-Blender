"""Times render-setting variants on one 4K frame: blender -b scene.blend --python bench.py"""
import os
import sys
import time

import bpy

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from gpu_setup import use_gpu  # noqa: E402

use_gpu()
scene = bpy.context.scene
c = scene.cycles
scene.frame_set(1)
variants = [
    ("warmup", {}),
    ("baseline", {}),
    ("biased_volume", {"volume_biased": True}),
    ("biased_volume_64spp", {"volume_biased": True, "samples": 64, "adaptive_threshold": 0.035}),
]
for name, settings in variants:
    for key, value in settings.items():
        setattr(c, key, value)
    scene.render.filepath = os.path.join(here, "..", "preview", f"bench_{name}.jpg")
    started = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"BENCH {name} {time.time() - started:.1f}s", flush=True)
