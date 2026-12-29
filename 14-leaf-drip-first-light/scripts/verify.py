"""Decodes the finished MP4 and checks format, motion continuity and the loop point."""
import json
from pathlib import Path
from subprocess import PIPE, Popen, check_output

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
movie = root / 'First_Light_1080p.mp4'
streams = json.loads(check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(movie)]))['streams']
assert len(streams) == 1
s = streams[0]
assert (s['codec_name'], s['width'], s['height'], s['r_frame_rate'], float(s['duration'])) == ('h264', 1920, 1080, '30/1', 8.0)

W, H, N = 1920, 1080, 240
overview = [1, 30, 58, 72, 100, 120, 127, 132, 142, 160, 190, 240]
snap = list(range(121, 133))
sheet, close = Image.new('RGB', (1440, 1080)), Image.new('RGB', (1320, 1000))
small, water, clipped, black = [], [], [], []
with Popen(['ffmpeg', '-v', 'error', '-xerror', '-i', str(movie), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=PIPE) as p:
    for i in range(1, N + 1):
        im = Image.frombytes('RGB', (W, H), p.stdout.read(W * H * 3))
        if i in overview:
            j = overview.index(i)
            sheet.paste(im.resize((480, 270), Image.Resampling.LANCZOS), (j % 3 * 480, j // 3 * 270))
        if i in snap:
            j = snap.index(i)
            close.paste(im.crop((710, 400, 930, 900)), (j % 6 * 220, j // 6 * 500))
        if i in (1, 58, 126, 137, 160, 240):
            im.save(root / 'preview' / f'First_Light_{i:03d}.jpg', quality=96)
        a = np.asarray(im)
        clipped.append((a.min(2) > 250).mean())
        black.append((a.max(2) < 3).mean())
        small.append(np.asarray(im.resize((480, 270), Image.Resampling.BOX), np.int16))
        water.append(np.asarray(im.crop((690, 380, 950, 1080)).resize((130, 350), Image.Resampling.BOX), np.int16))
    assert not p.stdout.read(1) and p.wait() == 0
sheet.save(root / 'preview' / 'Sequence.jpg', quality=95)
close.save(root / 'preview' / 'Snap.jpg', quality=95)
print('decoded', N, 'frames; peak near-white', max(clipped), 'peak black', max(black))
for name, x in (('whole frame', small), ('water column', water)):
    x = np.stack(x)
    step = np.abs(x - np.roll(x, 1, 0)).mean((1, 2, 3))     # step[0] is the loop point, 240 -> 1
    near = np.r_[step[1:6], step[-5:]]
    print(f'{name}: loop step {step[0]:.3f}, neighbours {near.min():.3f} to {near.max():.3f}, median {np.median(step):.3f}, '
          f'largest {step.max():.3f} at frame {int(step.argmax()) + 1}')
