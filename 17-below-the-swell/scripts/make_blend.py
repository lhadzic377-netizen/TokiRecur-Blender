"""Background build: writes the working .blend. Args: rebuild (re-read the sea under the camera)."""
import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import film

a = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
film.build(bpy.context.scene, rebuild='rebuild' in sys.argv)
bpy.ops.wm.save_as_mainfile(filepath='/tmp/below/work.blend', compress=False)
print('built in', round(time.time() - a, 1), 's')
