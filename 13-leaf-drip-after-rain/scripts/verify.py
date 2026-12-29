from pathlib import Path
from subprocess import check_output,Popen,PIPE
from PIL import Image
import numpy as np
import json

root=Path(__file__).resolve().parents[1]
fn=root/'After_Rain_1080p.mp4'
stream=json.loads(check_output(['ffprobe','-v','error','-show_streams','-of','json',str(fn)]))['streams']
assert len(stream)==1
s=stream[0]
assert (s['width'],s['height'],s['codec_name'],s['r_frame_rate'],float(s['duration']))==(1920,1080,'h264','30/1',8)
sheet=Image.new('RGB',(1440,1080))
neck=Image.new('RGB',(1200,720))
outline=[1,40,90,124,142,149,157,165,172,181,209,240]
pinch=[145,147,148,149,150,151,152,153,154,155,156,157]
errs=[]
with Popen(['ffmpeg','-v','error','-xerror','-i',str(fn),'-pix_fmt','rgb24','-f','rawvideo','-'],stdout=PIPE) as p:
    for i in range(1,241):
        im=Image.frombytes('RGB',(1920,1080),p.stdout.read(1920*1080*3))
        if i in outline:
            j=outline.index(i)
            sheet.paste(im.resize((480,270),Image.Resampling.LANCZOS),(j%3*480,j//3*270))
        if i in pinch:
            j=pinch.index(i)
            neck.paste(im.crop((860,487,1060,847)),(j%6*200,j//6*360))
        if i in (1,149,157,171,240):
            im.save(root/'preview'/f'After_Rain_{i:03d}.jpg',quality=98)
        region=np.array(im.crop((854,450,1066,1080)),dtype=np.int16)
        if i==1: first=region
        else: errs.append(np.abs(region-prev).mean())
        prev=region
    assert not p.stdout.read(1) and p.wait()==0
sheet.save(root/'preview'/'Sequence.jpg',quality=96)
neck.save(root/'preview'/'Release.jpg',quality=96)
print('240 decoded frames. Water region mean absolute RGB change:')
print('seam',np.abs(first-prev).mean(),'median',np.median(errs),'first steps',errs[:3],'last steps',errs[-3:])
print('largest change',np.argmax(errs)+2,max(errs))
