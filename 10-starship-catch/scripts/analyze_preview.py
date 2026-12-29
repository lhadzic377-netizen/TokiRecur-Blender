"""Validate every preview frame and create storyboards covering the complete film."""
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import json

ROOT = Path('/home/lukehadzic/starship-catch')
FRAMES = ROOT / 'preview' / 'frames'
OUT = ROOT / 'preview'
report = {'expected_frames': 480, 'frames': [], 'warnings': []}
means = []
previous = None
duplicates = []
differences = []
for frame in range(1, 481):
    path = FRAMES / ('frame_%04d.png' % frame)
    if not path.exists():
        report['warnings'].append('missing frame %d' % frame)
        continue
    with Image.open(path) as im:
        im = im.convert('RGB')
        if im.size != (640, 360):
            report['warnings'].append('wrong size at frame %d: %s' % (frame, im.size))
        small = im.resize((160, 90), Image.Resampling.BILINEAR)
        array = np.asarray(small, dtype=np.float32)
        gray = array.mean(axis=2)
        mean = float(gray.mean())
        std = float(gray.std())
        means.append(mean)
        if mean < 4 or std < 2:
            report['warnings'].append('black or flat frame %d: mean %.3f std %.3f' % (frame, mean, std))
        if previous is not None:
            difference = float(np.abs(gray - previous).mean())
            differences.append((frame, difference))
            if difference < 0.001:
                duplicates.append(frame)
        previous = gray
    report['frames'].append(frame)
report['missing_frames'] = sorted(set(range(1, 481)) - set(report['frames']))
report['duplicate_frames'] = duplicates
report['mean_luma_range'] = [min(means), max(means)] if means else None
report['largest_frame_differences'] = sorted(differences, key=lambda row: row[1], reverse=True)[:16]
report['cut_differences'] = {str(f): next((d for fr, d in differences if fr == f), None) for f in (121, 229, 361)}
if duplicates:
    report['warnings'].append('exact duplicate consecutive frames: %s' % duplicates[:30])
report['passed'] = not report['missing_frames'] and not duplicates and not any('black or flat' in w or 'wrong size' in w for w in report['warnings'])

# One frame per second gives a complete 20-second overview.
thumb_w, thumb_h = 320, 180
sheet = Image.new('RGB', (thumb_w * 4, (thumb_h + 24) * 5), (18, 20, 22))
draw = ImageDraw.Draw(sheet)
for second in range(20):
    frame = min(480, 1 + second * 24)
    path = FRAMES / ('frame_%04d.png' % frame)
    if not path.exists():
        continue
    im = Image.open(path).convert('RGB').resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
    x = (second % 4) * thumb_w
    y = (second // 4) * (thumb_h + 24)
    sheet.paste(im, (x, y + 24))
    draw.text((x + 8, y + 5), '%02d s | frame %d' % (second, frame), fill=(240, 240, 240))
sheet.save(OUT / 'starship-catch-storyboard.jpg', quality=92)

# Denser half-second sheets for each individual shot.
shots = [('A', 1, 120), ('B', 121, 228), ('C', 229, 360), ('D', 361, 480)]
for name, start, end in shots:
    frames = list(range(start, end + 1, 12))
    if frames[-1] != end:
        frames.append(end)
    cols = 4
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new('RGB', (thumb_w * cols, (thumb_h + 24) * rows), (18, 20, 22))
    draw = ImageDraw.Draw(sheet)
    for i, frame in enumerate(frames):
        path = FRAMES / ('frame_%04d.png' % frame)
        if not path.exists():
            continue
        im = Image.open(path).convert('RGB').resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        x = (i % cols) * thumb_w
        y = (i // cols) * (thumb_h + 24)
        sheet.paste(im, (x, y + 24))
        draw.text((x + 8, y + 5), 'Shot %s | %.2f s | f%d' % (name, (frame - 1) / 24, frame), fill=(240, 240, 240))
    sheet.save(OUT / ('contact-shot-%s.jpg' % name), quality=91)

with open(ROOT / 'cache' / 'preview-validation.json', 'w') as f:
    json.dump(report, f, indent=2)
print('PREVIEW_VALIDATION', json.dumps({k: v for k, v in report.items() if k != 'frames'}), flush=True)
if not report['passed']:
    raise SystemExit(2)
