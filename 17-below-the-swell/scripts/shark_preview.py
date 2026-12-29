"""Studio stills of the shark for checking anatomy. Args: list of view names."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import shark

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences if 'cycles' in bpy.context.preferences.addons else None
if prefs is None:
    bpy.ops.preferences.addon_enable(module='cycles'); prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'HIP'; prefs.get_devices_for_type('HIP')
for d in prefs.devices:
    d.use = d.type == 'HIP'
sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.view_settings.view_transform = 'AgX'
sc.render.resolution_x, sc.render.resolution_y = 1100, 620
rig, parts = shark.build(sc.collection)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.05, .09, .13, 1)
for loc, size, e in (((0, 0, 7), 8, 420), ((-6, -4, 1.5), 5, 110)):
    l = bpy.data.lights.new('a', 'AREA'); l.size = size; l.energy = e
    o = bpy.data.objects.new('a', l); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector((1, 0, 0)) - o.location).to_track_quat('-Z', 'Y').to_euler()
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
VIEWS = {
    'side': ((2.3, -8.5, .3), (2.3, 0, -.05), 50, dict(phase=.1, amp=.5, jaw=4)),
    'front': ((-4.2, .35, -.35), (1, 0, -.12), 50, dict(phase=.2, jaw=9)),
    'head': ((-1.1, -1.9, .1), (.62, 0, -.06), 50, dict(phase=0, amp=.0, jaw=3)),
    'open': ((-1.5, -.35, -.42), (.3, 0, -.12), 40, dict(phase=.3, jaw=46, lift=9, bite=1)),
    'tail': ((4.4, -2.4, .3), (4.4, 0, .05), 50, dict(phase=.1, amp=.3, jaw=4)),
    'under': ((-.55, -.25, -.75), (.42, 0, -.16), 30, dict(phase=.3, jaw=46, lift=9, bite=1)),
    'gape': ((-.75, .05, -.45), (.4, 0, -.12), 24, dict(phase=.3, jaw=52, lift=12, bite=1)),
}
for name in sys.argv[sys.argv.index('--') + 1:] or VIEWS:
    loc, at, lens, p = VIEWS[name]
    shark.pose(rig, **p)
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'/tmp/below/shark_{name}.png'
    bpy.ops.render.render(write_still=True)
