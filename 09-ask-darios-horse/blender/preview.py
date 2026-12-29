"""Runs inside Blender: tiled preview renders from arbitrary eyes, in a throwaway scene setup."""
import math
import bpy
import numpy as np
from mathutils import Vector

OUT = "/home/lukehadzic/ask-darios-horse/blender/cache/"


def shots(path, views, size=(700, 700), engine="BLENDER_WORKBENCH", cavity=True, samples=32, cols=None, color="SINGLE"):
    """views: list of (target xyz, direction to the eye, distance, lens)."""
    sc = bpy.context.scene
    r = sc.render
    keep = (sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
            r.image_settings.file_format, r.film_transparent)
    cd = bpy.data.cameras.new("_prev")
    cam = bpy.data.objects.new("_prev", cd)
    sc.collection.objects.link(cam)
    cd.clip_start = .02
    try:
        sc.camera = cam
        r.engine = engine
        r.resolution_x, r.resolution_y, r.resolution_percentage = size[0], size[1], 100
        r.image_settings.file_format = "PNG"
        if engine == "BLENDER_WORKBENCH":
            sh = sc.display.shading
            sh.light = "STUDIO"
            sh.color_type = color
            sh.single_color = (.62, .56, .52)
            sh.show_cavity = cavity
            sh.cavity_type = "BOTH"
            sh.show_shadows = False
        elif engine == "BLENDER_EEVEE":
            sc.eevee.taa_render_samples = samples
        elif engine == "CYCLES":
            sc.cycles.samples = samples
            sc.cycles.use_denoising = True
        tiles = []
        for i, (t, d, dist, lens) in enumerate(views):
            d = Vector(d).normalized()
            cam.location = Vector(t) + d * dist
            cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            cd.lens = lens
            r.filepath = OUT + "_tile.png"
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(OUT + "_tile.png", check_existing=False)
            a = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(a)
            tiles.append(a.reshape(size[1], size[0], 4))
            bpy.data.images.remove(im)
        cols = cols or min(len(tiles), 2)
        rows = math.ceil(len(tiles) / cols)
        sheet = np.ones((rows * size[1], cols * size[0], 4), np.float32)
        for i, t in enumerate(tiles):
            y = rows - 1 - i // cols
            x = i % cols
            sheet[y * size[1]:(y + 1) * size[1], x * size[0]:(x + 1) * size[0]] = t
        im = bpy.data.images.new("_sheet", cols * size[0], rows * size[1])
        im.pixels.foreach_set(sheet.ravel())
        im.filepath_raw = OUT + path
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
    finally:
        (sc.camera, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath,
         r.image_settings.file_format, r.film_transparent) = keep
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(cd)


BODY = [((0, 0, 1.05), (1, 0, .02), 7, 90), ((0, 0, 1.05), (0, -1, .02), 7, 90),
        ((0, 0, 1.05), (.7, -1, .15), 7, 90), ((0, 0, 1.05), (.5, 1, .2), 7, 90)]
HC = (0, -1.10, 1.80)
HEAD = [(HC, (1, 0, 0), 2.6, 100), (HC, (0, -1, .1), 2.6, 100), (HC, (.62, -1, .05), 2.6, 100),
        ((.08, -1.04, 1.87), (.9, -.5, .15), 1.0, 130)]
