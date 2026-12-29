from pathlib import Path
from subprocess import Popen, PIPE, check_output
import json
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[1]
movie=root/'Stormbreaker_Astra_1080p.mp4'
info=json.loads(check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(movie)]))['streams'][0]
assert (info['codec_name'],info['width'],info['height'],info['r_frame_rate'],float(info['duration']))==('h264',1920,1080,'30/1',8)
sheet=Image.new('RGB',(1440,1080))
wrap=Image.new('RGB',(1280,720))
samples=[]
clipped=[]
with Popen(['ffmpeg','-v','error','-xerror','-i',str(movie),'-pix_fmt','rgb24','-f','rawvideo','-'],stdout=PIPE) as p:
    for i in range(240):
        data=p.stdout.read(1920*1080*3)
        im=Image.frombytes('RGB',(1920,1080),data)
        if i%20==0:
            sheet.paste(im.resize((480,270),Image.Resampling.LANCZOS),((i//20%3)*480,i//60*270))
        if i in [238,239,0,1]:
            wrap.paste(im.resize((640,360),Image.Resampling.LANCZOS),((i%2)*640,(i<2)*360))
        a=np.asarray(im)
        clipped.append((a.min(axis=2)>250).mean())
        samples.append(np.asarray(im.resize((480,270),Image.Resampling.BOX)))
    assert not p.stdout.read(1) and p.wait()==0
sheet.save(root/'preview'/'Turntable.jpg',quality=95)
wrap.save(root/'preview'/'Seam.jpg',quality=95)
print('Decoded 240 frames at 1920x1080. Peak near-white pixel fraction:',max(clipped))
for label,frames in [('scene',np.asarray(samples)),('grip',np.asarray(samples)[:,115:224,186:292])]:
    steps=np.array([np.abs(frame.astype('i2')-frames[i-1]).mean() for i,frame in enumerate(frames)])
    print(label,'seam, median, p95, max',steps[0],*np.percentile(steps,[50,95,100]))
