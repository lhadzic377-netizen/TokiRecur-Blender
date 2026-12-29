import json,subprocess
import cv2,numpy as np
from flight import *
from PIL import Image,ImageDraw
cv2.setNumThreads(3)
def audio(path):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a','-f','f32le','-']),'f').reshape(-1,2)
def meter(path):
    r=subprocess.run(['ffmpeg','-v','info','-nostdin','-i',str(path),'-vn','-filter:a','loudnorm=I=-16:TP=-1.5:LRA=12:print_format=json','-f','null','-'],capture_output=True,text=True,check=True)
    return json.loads(r.stderr[r.stderr.rfind('{'):r.stderr.rfind('}')+1])
def probe(p):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
times=[3.6,9.3,14.1,18.55,21.5,24.8,31.3,34.6,38.1,42.77,45.6,48.56,52.6,56.34,59.32,63.1,67.2,70.6,73.8,76.4,79.11,84.7,88.7,91.53,94.8,98.74,101.6,104,107,109,112.56,114.48,117.6,119.7,121.3,124.61,128.58,133.53,138.41,144.58,149.12,153.51,158,163]
frames=[round(t*fps) for t in times]
sheet=Image.new('RGB',(1680,11*262),(11,24,37))
draw=ImageDraw.Draw(sheet)
master=out/'Arena.mp4'
report={}
for name,width,start,stop in [('Arena',3840,0,F[-1]),('Arena-1080',1920,0,F[-1]),('TwentyFive',3840,F[9],F[13]),('WhiteSignature',3840,F[14],F[-1])]:
    p=out/(name+'.mp4')
    v,a=probe(p)
    count=stop-start
    print(name,v['nb_frames'],v['width'],v['height'],v['avg_frame_rate'],a['sample_rate'],a['duration'],flush=True)
    assert int(v['nb_frames'])==count and v['avg_frame_rate']=='48/1' and v['width']==width and v['height']==width*9//16
    assert a['channels']==2 and a['sample_rate']=='48000' and abs(float(a['duration'])-count/fps)<.03
    report[name]=[width,int(v['height']),int(count)]
mix=audio(master);song=audio(music['audio']['path'])
assert len(mix)>=len(song)
corr=[]
for t in range(0,160,8):
    x=slice(t*48000,(t+8)*48000)
    corr.append(float(np.corrcoef(mix[x,0],song[x,0])[0,1]))
print('Source correlation by 8s block',np.round(corr,4),flush=True)
levels=meter(master)
print('Master',levels['input_i'],'LUFS,',levels['input_tp'],'dBTP',flush=True)
assert float(levels['input_tp'])<0 and min(corr)>.89
report['audio']={'LUFS':levels['input_i'],'dBTP':levels['input_tp'],'correlation':corr,'source_samples':len(song)}
cap=cv2.VideoCapture(str(master))
prev=None;changes=[];repeats=[];n=0
while True:
    ok,b=cap.read()
    if not ok:break
    assert b.shape==(2160,3840,3)
    sample=b[::16,::16].astype('f')
    if n>fps:
        assert 8<sample.mean()<248,n
        if n not in F:
            if np.array_equal(sample,prev):repeats.append(n)
            changes.append(float(abs(sample-prev).mean()))
    if n in frames:
        j=frames.index(n)
        x=j%4*420;y=j//4*262
        sheet.paste(Image.fromarray(cv2.resize(b,(416,234),interpolation=cv2.INTER_AREA)[:,:,::-1]),(x,y))
        draw.text((x+8,y+238),f'{n/48:06.2f}    {titles[scene(n)]}',fill=(238,246,252))
    if n in [7*48,48*48,104*48,113*48,162*48]:
        cv2.imwrite(str(out/f'Frame-{n//48}.jpg'),cv2.resize(b,(1600,900),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,97])
    if n==162*48:
        cv2.imwrite(str(out/'Signature.png'),b)
        mask=b[500:1550,290:3540]
        white=(mask.min(2)>213)&(np.ptp(mask,axis=2)<40)
        red=(mask[:,:,2]>169)&(mask[:,:,0]<120)
        print('White smoke coverage',white.mean(),'red fraction',red.mean(),flush=True)
        assert white.mean()>.035 and red.mean()<.001
    if n%1200==0:print('Decoded',n,flush=True)
    prev=sample;n+=1
cap.release()
print('Decoded',n,'live repeats',repeats[:8],'maximum adjacent frame difference',max(changes))
assert n==F[-1] and not repeats
sheet.save(out/'Performance.jpg',quality=94)
report['decoded']=n;report['live_repeats']=len(repeats)
(cache/'master-report.json').write_text(json.dumps(report,indent=2))
