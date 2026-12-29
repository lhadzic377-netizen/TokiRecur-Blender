from pathlib import Path
from math import pi, sin, cos, radians
import bpy
from mathutils import Vector as V, Matrix

ROOT = Path(__file__).resolve().parents[1]
N = 240
U = .00255
TILT = Matrix.Rotation(radians(-18), 3, 'Y')
PIVOT = V((0, 0, 215))
LEVEL = V((0, 0, 216))
HEAD = LEVEL + TILT @ PIVOT

def at(p, t):
    return Matrix.Rotation(2*pi*t/N, 3, 'Z') @ (HEAD + TILT @ V(p))

def device():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'HIP'
        prefs.refresh_devices()
        devices = prefs.get_devices_for_type('HIP')
        if any(d.type == 'HIP' for d in devices):
            for d in devices:
                d.use = d.type == 'HIP'
            print('HIP', [d.name for d in devices if d.use], flush=True)
            return 'GPU'
    except RuntimeError as exc:
        print(exc)
    print('Using CPU', flush=True)
    return 'CPU'
