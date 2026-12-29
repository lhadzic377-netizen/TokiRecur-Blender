"""Decode every frame and flag changes that are not explained by the planned cuts."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1])
preview = path.name == 'starship-catch-preview.mp4'
w,h = (640,360) if preview else (3840,2160)
probe = subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)])
video, = json.loads(probe)['streams']
assert (video['width'],video['height'],video['r_frame_rate'],int(video['nb_frames'])) == (w,h,'24/1',480)
assert abs(float(video['duration'])-20) < .001
cmd = ['ffmpeg','-nostdin','-v','error','-xerror','-i',str(path),'-vf',
       'scale=320:180:flags=area','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
frames = np.frombuffer(subprocess.check_output(cmd),np.uint8).reshape(480,180,320,3)
luma = (frames[:,:,:,0]*.2126 + frames[:,:,:,1]*.7152 + frames[:,:,:,2]*.0722).astype(np.float32)
means = luma.mean((1,2))
assert means.min()>4 and luma.std((1,2)).min()>2
diff = np.abs(np.diff(luma,axis=0)).mean((1,2))
cuts = (121,229,361)
changes = sorted(((round(float(d),3),i) for i,d in enumerate(diff,2) if i not in cuts),reverse=True)
flashes = []
for i in range(1,479):
    if i+1 in cuts or i+2 in cuts:
        continue
    # A one-frame flash departs from both neighbours, then returns to the old level.
    if min(diff[i-1],diff[i]) > 6 and abs(means[i]-(means[i-1]+means[i+1])/2)>6:
        flashes.append(i+1)
summary = {'file':path.name,'width':w,'height':h,'decoded':len(frames),'seconds':20,
           'largest_noncut_changes':changes[:10], 'possible_flashes':flashes,
           'cut_changes':{n:float(diff[n-2]) for n in cuts}}
(root/'cache'/f'{path.stem}-checks.json').write_text(json.dumps(summary,indent=2))
print(summary,flush=True)
if not preview and path.suffix == '.mp4':
    for i in range(0,480,24):
        sheet = frames[i:i+24].reshape(4,6,180,320,3).transpose(0,2,1,3,4).reshape(720,1920,3)
        Image.fromarray(sheet).save(root/'renders'/f'review-{i//24:02d}.jpg',quality=93)
if flashes:
    raise RuntimeError('Review possible flicker in the flagged frames')
