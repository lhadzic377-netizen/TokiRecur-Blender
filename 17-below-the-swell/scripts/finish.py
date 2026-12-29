"""Turns finished frames plus soundtrack into the MP4, then checks the result frame by frame."""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from scipy.io import wavfile

import timeline as T

ROOT = Path(__file__).resolve().parents[1]
FRAMES, OUT, WAV = Path('/tmp/below/final'), ROOT / 'Below_the_Swell_v2_1080p.mp4', ROOT / 'Below_the_Swell_soundtrack.wav'

missing = [f for f in range(1, T.FRAMES + 1) if not (FRAMES / f'p{f:04d}.png').exists()]
assert not missing, f'missing frames {missing[:10]}'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(T.FPS), '-i', str(FRAMES / 'p%04d.png'), '-i', str(WAV), '-map', '0:v', '-map', '1:a',
                '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', '-vf', 'scale=out_color_matrix=bt709:out_range=tv',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '320k', '-t', '24', '-movflags', '+faststart', str(OUT)], check=True)
info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', str(OUT)], capture_output=True, text=True, check=True).stdout)
v, a = info['streams']
print(v['codec_name'], v['width'], v['height'], v['r_frame_rate'], v['nb_read_frames'], 'frames |', a['codec_name'], a['sample_rate'], a['channels'], '|', info['format']['duration'], 's', round(int(info['format']['size']) / 1e6, 1), 'MB')

cap, small, mean = cv2.VideoCapture(str(OUT)), [], []
while True:
    ok, im = cap.read()
    if not ok:
        break
    g = cv2.cvtColor(cv2.resize(im, (240, 135), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    small.append(g); mean.append(g.mean())
small, mean = np.array(small), np.array(mean)
# A one-frame glitch differs from both neighbours while the neighbours agree with each other.
n = np.arange(1, len(small) - 1)
odd = np.abs(small[n] - (small[n - 1] + small[n + 1]) / 2).mean((1, 2)) / (np.abs(small[n + 1] - small[n - 1]).mean((1, 2)) + .6)
bump = np.abs(mean[n] - (mean[n - 1] + mean[n + 1]) / 2)
flash = np.array([float(np.max([T.flash((f + k) / T.FPS)[0] for k in (-1, 0, 1)])) for f in n])
sus = [(int(f + 1), round(float(o), 2), round(float(b), 2)) for f, o, b, s in zip(n, odd, bump, flash) if (b > 1.2 or o > 1.1) and s < .03]
print('frames that stand out (not lightning):', sus)
print('black from frame', int(np.argmax(mean < .5)) + 1 if (mean < .5).any() else None, '| brightest', int(mean.argmax()) + 1, round(float(mean.max()), 1))
sr, x = wavfile.read(WAV)
x = x.astype(np.float32) / 32768
e = np.convolve((x ** 2).sum(1), np.ones(480) / 480, 'same')
print('hit in sound', round(float(e.argmax() / sr), 3), 's; hit in picture', T.HIT, 's; clipped samples', int((np.abs(x) > .999).sum()))
