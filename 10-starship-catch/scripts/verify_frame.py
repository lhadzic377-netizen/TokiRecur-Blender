"""Inspect complete EXRs, including the pixel data, before accepting them as resumable."""
from pathlib import Path
import bpy
import numpy as np


def inspect_frame(filename):
    path = Path(filename)
    if path.stat().st_size < 100000:
        raise ValueError(f'Incomplete frame: {path}')
    image = bpy.data.images.load(str(path),check_existing=False)
    try:
        if tuple(image.size) != (3840,2160) or not image.is_float:
            raise ValueError(f'Expected linear 3840x2160 EXR: {path}')
        pixels = np.empty(len(image.pixels),dtype=np.float32)
        image.pixels.foreach_get(pixels)
        if not np.isfinite(pixels).all():
            raise ValueError(f'Non-finite pixels: {path}')
        rgb = pixels.reshape(2160,3840,4)[::12,::12,:3]
        luma = rgb @ [.2126,.7152,.0722]
        if np.ptp(np.percentile(luma,[1,99])) < .01:
            raise ValueError(f'Black or flat output: {path}')
        return float(luma.mean())
    finally:
        bpy.data.images.remove(image)


if __name__ == '__main__':
    for path in sorted((Path(__file__).resolve().parents[1]/'renders/stills').glob('*.exr')):
        print(path.name, 'mean luminance', inspect_frame(path))
