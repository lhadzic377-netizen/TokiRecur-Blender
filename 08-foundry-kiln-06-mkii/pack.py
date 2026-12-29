import bpy
from pathlib import Path
from mathutils import Vector
p=Path(__file__).parent
s=bpy.context.scene
assert bpy.app.background and bpy.data.filepath==str(p/'Kiln-06-II.blend')
assert not (p/'Kiln-06-II-Model.blend').exists() or (p/'Kiln-06-II-Model.blend').stat().st_mtime<Path(__file__).stat().st_mtime
s.camera=None
s.world=None
s.compositing_node_group=None
for c in list(s.collection.children):
    if not c.name.startswith('KILN'):s.collection.children.unlink(c)
bpy.data.orphans_purge(do_recursive=True)
bpy.context.preferences.filepaths.save_version=0
s.name='KILN 06 Mk II | Character'
s.render.filepath='//Kiln-06-II-model_'
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active
            r=sp.region_3d
            r.view_perspective='ORTHO'
            r.view_location=(0,0,4.35)
            r.view_rotation=Vector((-7.1,18,-.28)).to_track_quat('-Z','Y')
            r.view_distance=14.5
            sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
            sp.overlay.show_overlays=False
            sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
bpy.context.view_layer.update()
assert len(s.objects)>2165
print(len(s.objects),len(s.collection.children))
bpy.ops.wm.save_as_mainfile(filepath=str(p/'Kiln-06-II-Model.blend'),compress=True)
