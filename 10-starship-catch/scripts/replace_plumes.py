"""Refresh just the burner geometry without invalidating Mantaflow's source history."""
import bpy
from pathlib import Path

root = Path(__file__).resolve().parents[1]
targets = {o.data.name:o for o in bpy.data.objects if 'joined volumetric plume' in o.name}
assert len(targets)==6
with bpy.data.libraries.load(str(root/'cache/burner.blend')) as (src,dst):
    labels = list(targets)
    assert set(labels).issubset(src.meshes)
    dst.meshes = labels.copy()
for label,mesh in zip(labels,dst.meshes):
    assert mesh and len(mesh.polygons) < len(targets[label].data.polygons)
    targets[label].data = mesh
    obj = targets[label]
    if obj.parent['engine_index'] < 3:
        import sys
        sys.path.insert(0,str(root/'scripts'))
        from exhaust import distortion
        distortion(obj.parent,obj.users_collection[0],obj.parent['engine_index'])
        wake = next(c for c in obj.parent.children if c.name.startswith('Thermal wake'))
        wake.animation_data_create()
        wake.animation_data.action = obj.animation_data.action
        wake.animation_data.action_slot = obj.animation_data.action_slot
bpy.ops.wm.save_as_mainfile(filepath=str(root/'review.blend'),compress=True)
