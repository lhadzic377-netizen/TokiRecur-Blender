from staging import *
import soundfile as sf
import cv2,subprocess,json
from PIL import Image,ImageDraw
cv2.setNumThreads(2)
for name,w in [('Platinum',3840),('Platinum-1080',1920)]:
    path=P/(name+'.mp4')
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams']
    v,a=streams
    print(name,v['width'],v['height'],v['nb_frames'],v['avg_frame_rate'],a['duration'],a['channels'])
    assert (v['width'],v['height'])==(w,w*9//16) and v['avg_frame_rate']=='48/1' and int(v['nb_frames'])==N
    assert float(a['duration'])==42 and int(a['sample_rate'])==48000 and a['channels']==2
path=P/'Platinum.mp4'
audio=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a','-f','f32le','-']),'f').reshape(-1,2)
wave,sr=sf.read(P.parent/'Horizon.wav')
cc=np.corrcoef(wave[:,0],audio[:len(wave),0])[0,1]
print('peak',abs(audio).max(),'mix correlation',cc)
assert abs(audio).max()<1 and cc>.987
cap=cv2.VideoCapture(str(path))
samples=[round(t*fps) for t in [1.6,4.1,6.8,7.7,10.35,12.65,13.2,15,17.85,18.33,20.5,22.67,23.6,26,29,31.4,33.5,35.7,37.66,39.13,40.65]]
contact=Image.new('RGB',(1536,7*310),(15,28,45))
ink=ImageDraw.Draw(contact)
n=0;prev=None;dupes=[]
while True:
    ok,b=cap.read()
    if not ok:break
    assert b.shape==(2160,3840,3)
    mini=b[::12,::12].astype(float)
    if 15<n<N-20:
        assert 6<mini.mean()<248,n
        if np.array_equal(mini,prev):dupes.append(n)
    if n in samples:
        k=samples.index(n);x=k%3*512;y=k//3*310
        contact.paste(Image.fromarray(cv2.resize(b,(510,287),interpolation=cv2.INTER_AREA)[:,:,::-1]),(x,y))
        ink.text((x+7,y+289),f'{n/fps:.2f}    '+titles[shot(n/fps)])
    if n in (192,960,1392):
        label={192:'Carrier',960:'Spirit',1392:'Formation'}[n]
        cv2.imwrite(str(P/(label+'.jpg')),cv2.resize(b,(1920,1080),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,96])
    n+=1;prev=mini.copy()
print('Decoded',n,'repeats',dupes[:5])
assert not dupes and n==N
contact.save(P/'Shots.jpg',quality=94)
