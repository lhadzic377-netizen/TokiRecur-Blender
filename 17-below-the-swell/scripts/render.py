"""Renders frames of the open file to HDR EXR (colour + depth).

Args: out_dir percent samples first last step   (or a comma list instead of first last step)
During the waterline each frame is rendered twice: once in air (a), once in water (b).
"""
import sys
import time
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import film
import timeline as T

a = sys.argv[sys.argv.index('--') + 1:]
out, pct, samples = Path(a[0]), int(a[1]), int(a[2])
frames = [int(x) for x in a[3].split(',')] if ',' in a[3] or len(a) == 4 else list(range(int(a[3]), int(a[4]) + 1, int(a[5]) if len(a) > 5 else 1))
out.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene
print('gpu', film.gpu())
sc.render.resolution_percentage = pct; sc.cycles.samples = samples
sc.view_layers[0].use_pass_z = True
im = sc.render.image_settings
im.media_type = 'MULTI_LAYER_IMAGE'; im.file_format = 'OPEN_EXR_MULTILAYER'; im.color_depth = '16'; im.exr_codec = 'DWAA'
c = np.load(film.CACHE / 'camera.npz')
cam = sc.camera
sub = bpy.data.node_groups['Film State'].nodes['Submerged'].outputs[0]
dep = bpy.data.node_groups['Film State'].nodes['Depth'].outputs[0]
GAP = .045


def shoot(path):
    if path.exists():
        return
    part = path.with_suffix('.part.exr')
    sc.render.filepath = str(part)
    b = time.time()
    bpy.ops.render.render(write_still=True)
    part.rename(path)
    print('DONE', path.name, round(time.time() - b, 2), 's', flush=True)


for f in frames:
    h = c['h'][f - 1]
    if abs(h) >= GAP:
        sc.frame_set(f)
        shoot(out / f'f{f:04d}.exr')
        continue
    # The eye is a point but the glass is not: render both sides, join them along the waterline later.
    drv = cam.animation_data.action
    film_z = [k for k in film.curves(drv) if k.data_path == 'location' and k.array_index == 2][0]
    for tag, want in (('a', max(h, GAP)), ('b', min(h, -GAP))):
        keep = [(k.co[1], k) for k in film_z.keyframe_points if abs(k.co[0] - f) <= 1.5]
        for v, k in keep:
            k.co[1] = v + want - h
        curves = [k for k in film.curves(bpy.data.node_groups['Film State'].animation_data.action) if 'Submerged' in k.data_path or '"Depth"' in k.data_path]
        for k in curves:
            k.mute = True
        sub.default_value, dep.default_value = float(tag == 'b'), 0.
        sc.frame_set(f)
        sub.default_value, dep.default_value = float(tag == 'b'), 0.
        bub = bpy.data.objects['Bubbles']; act = bub.animation_data.action; bub.animation_data.action = None
        bub.hide_render = tag == 'a'
        shoot(out / f'f{f:04d}{tag}.exr')
        bub.animation_data.action = act
        for v, k in keep:
            k.co[1] = v
        for k in curves:
            k.mute = False
