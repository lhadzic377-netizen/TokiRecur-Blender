import numpy as np,cv2,subprocess,json,soundfile as sf
from flight import *
from PIL import Image,ImageDraw
cv2.setNumThreads(2)
times=[.71,1.71,2.18,2.81,3.83,4.64,5.17,6.88,7.46,8.33,9.78,11.46,12.47,13.83,15.75,16.45,17.76,18.96]
keys=[round(t*fps) for t in times]
board=Image.new('RGB',(1536,6*306),(13,20,32))
ink=ImageDraw.Draw(board)
for file,width in [('Ascent',3840),('Ascent-1080',1920)]:
    path=P/(file+'.mp4')
    v,a=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams']
    print(file,v['nb_frames'],v['width'],v['height'],v['avg_frame_rate'],a['channels'],a['duration'])
    assert int(v['nb_frames'])==N and v['width']==width and v['height']==width*9//16 and v['avg_frame_rate']=='48/1'
    assert int(a['sample_rate'])==48000 and a['channels']==2 and abs(float(a['duration'])-seconds)<.03
    cap=cv2.VideoCapture(str(path))
    n=0;prev=None;delta=[];dupes=[]
    while True:
        ok,b=cap.read()
        if not ok:break
        sample=cv2.resize(b,(320,180),interpolation=cv2.INTER_AREA)
        if n>28 and n<N-44:
            assert 8<sample.mean()<248,n
            if np.array_equal(prev,sample):dupes.append(n)
            delta.append((cv2.absdiff(sample,prev).mean(),n))
        if width==3840:
            if n in keys:
                i=keys.index(n)
                x=i%3*512;y=i//3*306
                board.paste(Image.fromarray(cv2.resize(b,(510,287),interpolation=cv2.INTER_AREA)[:,:,::-1]),(x,y))
                ink.text((x+6,y+287),f'{n/fps:.2f} s')
            if n==360:cv2.imwrite(str(P/'Ascent.jpg'),cv2.resize(b,(1600,900),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,97])
        prev=sample;n+=1
    print('decoded',n,'duplicates',dupes[:6],'cuts',sorted(delta,reverse=True)[:3])
    assert n==N and not dupes
    mix=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a','-f','f32le','-']),dtype='f').reshape(-1,2)
    original,sr=sf.read(P/'Ascent.wav')
    corr=np.corrcoef(mix[:len(original),0],original[:,0])[0,1]
    print('Audio correlation',corr,'peak',np.max(abs(mix)))
    assert corr>.98 and np.max(abs(mix))<1.
    assert mix[3*sr:8*sr].std()>4*mix[:sr].std()
board.save(P/'Sequence.jpg',quality=94)
