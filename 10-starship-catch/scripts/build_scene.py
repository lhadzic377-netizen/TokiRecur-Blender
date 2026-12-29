"""Build the complete editable Starship catch scene from the approved blank file.

Run with Blender in background mode:
  blender -b starship-catch.blend --python scripts/build_scene.py
"""
import os
import sys
import json
import math
import time
from mathutils import Vector
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = "/home/lukehadzic/starship-catch/"

from materials import make_materials
from build_ship import build_ship, optimize_flame_meshes
from build_tower import build_tower
from build_site import build_site
from build_lighting import build_lighting
from animate_scene import animate_all, F
from build_fluid import build_fluid_smoke


def clear_project_scene():
    # This file is the dedicated blank project created for this film.
    for marker in list(bpy.context.scene.timeline_markers):
        bpy.context.scene.timeline_markers.remove(marker)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for world in list(bpy.data.worlds):
        bpy.data.worlds.remove(world)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def configure_render(scene):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 512
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.adaptive_min_samples = 32
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 6
    scene.cycles.glossy_bounces = 8
    scene.cycles.transmission_bounces = 12
    scene.cycles.volume_bounces = 2
    scene.cycles.use_volume_guiding = False
    scene.cycles.volume_biased = True
    scene.cycles.volume_step_rate = 2.0
    scene.cycles.volume_max_steps = 128
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    try:
        scene.cycles.denoising_quality = 'HIGH'
        scene.cycles.denoising_prefilter = 'ACCURATE'
    except Exception:
        pass
    scene.cycles.use_light_tree = True
    scene.render.resolution_x = 3840
    scene.render.resolution_y = 2160
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.fps_base = 1.0
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '16'
    try:
        scene.render.image_settings.exr_codec = 'ZIP'
    except Exception:
        pass
    scene.render.filepath = ROOT + 'renders/frames/frame_'
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    try:
        scene.view_settings.view_transform = 'Khronos PBR Neutral'
    except Exception:
        scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = -.52
    scene.view_settings.gamma = 1.0
    scene.render.use_persistent_data = True
    scene['render_spec'] = '3840x2160 | 480 frames | 24 fps | Cycles HIP/HIPRT | up to 512 samples | adaptive 0.01 | 16-bit EXR'
    scene['master_video'] = 'ProRes 422 HQ plus high-quality H.264; silent'


def contact_report(scene, ship, tower):
    scene.frame_set(F(13))
    bpy.context.view_layer.update()
    rows = []
    for fitting, arm in zip(ship['fittings'], tower['arms']):
        side = fitting['side']
        ship_point = fitting['contact'].matrix_world.translation
        rail_local = Vector((-9.0, -side * 0.50, 0.0))
        rail_point = arm['pivot'].matrix_world @ rail_local
        error = (ship_point - rail_point).length
        rows.append({'side': side, 'ship_contact': list(ship_point), 'rail_contact': list(rail_point),
                     'error_m': error})
    return rows


def main():
    t0 = time.time()
    clear_project_scene()
    scene = bpy.context.scene
    scene.name = 'Starship Catch | Flight 15'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    m = make_materials()
    print('BUILD ship', flush=True)
    ship = build_ship(m)
    optimize_flame_meshes(ship)
    print('BUILD tower', flush=True)
    tower = build_tower(m)
    print('BUILD site', flush=True)
    site = build_site(m)
    print('BUILD lighting', flush=True)
    lighting = build_lighting(m)
    print('BUILD animation', flush=True)
    fluid = None
    if os.environ.get('FLUID_BAKE', '0') == '1':
        animation = animate_all(ship, tower, m, with_steam=False)
        fluid = build_fluid_smoke(m, ship,
                                  resolution=int(os.environ.get('FLUID_RESOLUTION', '48')),
                                  end=int(os.environ.get('FLUID_END', '480')),
                                  tag=os.environ.get('FLUID_TAG', 'v1'))
    else:
        animation = animate_all(ship, tower, m, with_steam=True)
    configure_render(scene)
    # Keep the supplied references inside the editable file as packed image datablocks.
    for filename in ('01-ship-catch.jpeg', '02-tower-catch.jpeg', '03-wide-approach.png'):
        image = bpy.data.images.load(ROOT + 'references/' + filename, check_existing=True)
        image.name = 'REFERENCE | ' + filename
        image.pack()
    contacts = contact_report(scene, ship, tower)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    # Store useful handoff metadata in the file itself.
    scene['ship_length_m'] = 52.0
    scene['ship_diameter_m'] = 9.0
    scene['tower_height_m'] = 146.0
    scene['heat_tile_count'] = bpy.data.objects['Ship_42 | individual hexagonal heat tiles']['tile_count']
    scene['contact_max_error_m'] = max(row['error_m'] for row in contacts)
    scene['reference_note'] = 'Close visual match to supplied photographs; unpublished dimensions are photo-estimated.'
    if fluid:
        scene['steam_simulation'] = 'Blender gas domain with animated inflows and ground collision; OpenVDB ALL cache'
        scene['fluid_cache_directory'] = fluid['report']['cache_directory']
    else:
        scene['steam_simulation'] = 'Editable 24 Hz buoyant puff integration; procedural fluid proxy, not a Navier-Stokes cache'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.environ.get('BUILD_PATH',ROOT + 'starship-catch.blend'), compress=True)
    report = {
        'seconds': round(time.time() - t0, 3),
        'objects': len(bpy.data.objects),
        'meshes': len(bpy.data.meshes),
        'materials': len(bpy.data.materials),
        'heat_tiles': scene['heat_tile_count'],
        'ship_length_m': 52.0,
        'ship_diameter_m': 9.0,
        'tower_height_m': 146.0,
        'frames': [1, 480],
        'fps': 24,
        'contact_frame': F(13),
        'contacts': contacts,
        'blend_bytes': os.path.getsize(os.environ.get('BUILD_PATH',ROOT + 'starship-catch.blend')),
        'steam_simulation': scene['steam_simulation'],
        'fluid': fluid['report'] if fluid else None,
    }
    with open(ROOT + 'cache/build-report.json', 'w') as f:
        json.dump(report, f, indent=2)
    print('BUILD_REPORT', json.dumps(report), flush=True)
    print('BUILD_COMPLETE', os.environ.get('BUILD_PATH',ROOT + 'starship-catch.blend'), flush=True)


if __name__ == '__main__':
    main()
