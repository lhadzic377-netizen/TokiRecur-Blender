"""Decodes the finished MP4 and checks format, exposure, noise and the loop point."""
import json
from pathlib import Path
from subprocess import PIPE, Popen, check_output

import cv2
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
frames = Path('/tmp/bonfire/frames')
movie = root / 'Ember_Shore_1080p.mp4'
streams = json.loads(check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(movie)]))['streams']
assert len(streams) == 1
s = streams[0]
assert (s['codec_name'], s['width'], s['height'], s['r_frame_rate'], float(s['duration'])) == ('h264', 1920, 1080, '30/1', 8.0)

W, H, N = 1920, 1080, 240
overview = [1, 25, 50, 75, 98, 104, 112, 125, 150, 180, 210, 240]
sheet, seam = Image.new('RGB', (1440, 1080)), Image.new('RGB', (1280, 720))
clipped = []
with Popen(['ffmpeg', '-v', 'error', '-xerror', '-i', str(movie), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=PIPE) as p:
    for i in range(1, N + 1):
        im = Image.frombytes('RGB', (W, H), p.stdout.read(W * H * 3))
        if i in overview:
            j = overview.index(i)
            sheet.paste(im.resize((480, 270), Image.Resampling.LANCZOS), (j % 3 * 480, j // 3 * 270))
        if i in (239, 240, 1, 2):
            j = (239, 240, 1, 2).index(i)
            seam.paste(im.resize((640, 360), Image.Resampling.LANCZOS), (j % 2 * 640, j // 2 * 360))
        if i in (1, 60, 112, 150, 240):
            im.save(root / 'preview' / f'Ember_Shore_{i:03d}.jpg', quality=96)
        clipped.append((np.asarray(im).min(2) > 250).mean())
    assert not p.stdout.read(1) and p.wait() == 0
sheet.save(root / 'preview' / 'Sequence.jpg', quality=95)
seam.save(root / 'preview' / 'Seam.jpg', quality=95)
print(f'decoded {N} frames; largest pure-white share {max(clipped):.5f}')

# Continuity is measured on the uncompressed frames, where video compression cannot hide or add steps.
regions = {'whole': np.s_[:], 'flames': np.s_[100:760, 940:1300], 'sky': np.s_[60:600, 60:700], 'sand': np.s_[850:940, 60:600], 'water': np.s_[950:1080, 850:1350]}
steps = {k: [] for k in regions}
load = lambda i: cv2.imread(str(frames / f'ember_shore_{i:04d}.png'), -1)[..., :3].astype(np.float32) / 257
prev = load(N)
for i in range(1, N + 1):
    now = load(i)
    for k, sl in regions.items():
        steps[k].append(float(np.abs(now[sl] - prev[sl]).mean()))
    prev = now
for k, v in steps.items():
    v = np.array(v)            # v[0] is the loop point, frame 240 to frame 1
    print(f'{k:7s} loop step {v[0]:.3f} | median {np.median(v):.3f}, 95th percentile {np.percentile(v, 95):.3f}, largest {v.max():.3f} at frame {int(v.argmax()) + 1}')
