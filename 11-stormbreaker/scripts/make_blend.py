"""Headless build for testing: blender -b --factory-startup --python make_blend.py -- out.blend"""
import sys

import bpy

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import build  # noqa: E402

build.build()

out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
stats = bpy.context.scene.statistics(bpy.context.view_layer)
print("SAVED", out, stats)
