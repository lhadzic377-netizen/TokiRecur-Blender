from pathlib import Path
import bpy
P=Path(__file__).parent.parent
assert bpy.app.background and bpy.data.filepath==str(P/'Skyline/Arena/Arena.blend')
S=bpy.context.scene
assert S.name=='ARENA | 25 aircraft' and not (P/'CascadeRange.blend').exists()
for scene in list(bpy.data.scenes):
    if scene!=S:bpy.data.scenes.remove(scene)
for c in list(S.collection.children):
    if not c.name.startswith('20   /'):S.collection.children.unlink(c)
S.name='Cascade Range | Landscape'
S.timeline_markers.clear()
S.camera.animation_data_clear();S.camera.data.animation_data_clear()
from mathutils import Vector
S.camera.location=(0,3840,6700)
S.camera.rotation_euler=Vector((630,-1070,-11000)).to_track_quat('-Z','Y').to_euler()
S.camera.data.lens=43
S.frame_start=1;S.frame_end=1;S.frame_set(1)
S.render.filepath='//Cascades_'
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
print(S.name,[(o.name,o.type) for o in S.objects])
bpy.ops.wm.save_as_mainfile(filepath=str(P/'CascadeRange.blend'),compress=True)
