"""Update only carriage animation; the fluid sources and their paths remain unchanged."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).parent))
from animate_scene import animate_tower

objects = bpy.data.objects
carriage = objects['CHOPSTICK_CARRIAGE']
arms = [dict(pivot=objects['Chopstick arm '+label+' | pivot'],side=side)
        for label,side in [('L',1),('R',-1)]]
carriage.animation_data_clear()
animate_tower(dict(carriage=carriage, arms=arms))
sc = bpy.context.scene
sc.frame_set(313)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space = area.spaces.active
            space.region_3d.view_perspective = 'CAMERA'
            space.overlay.show_overlays = False
bpy.ops.wm.save_as_mainfile(filepath=str(Path(bpy.data.filepath).with_name('seated.blend')),compress=True)
