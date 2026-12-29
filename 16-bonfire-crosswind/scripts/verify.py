import sys,json,subprocess
import cv2
from wood import *
cv2.setNumThreads(6)
movie=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'Crosswind_1080p.mp4'
streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))['streams']
assert len(streams)==1
s=streams[0]
print({k:s[k] for k in ('codec_name','pix_fmt','r_frame_rate','width','height','duration','nb_frames')})
assert (s['codec_name'],s['width'],s['height'],s['r_frame_rate'],float(s['duration']))==('h264',1920,1080,'30/1',8)
out=ROOT/'preview'
def tiles(views,name,columns,width):
    h=width*9//16
    row=[cv2.resize(im,(width,h),interpolation=cv2.INTER_AREA) for im in views]
    grid=np.vstack([np.hstack(row[j:j+columns]) for j in range(0,len(row),columns)])
    assert cv2.imwrite(str(out/(name+'.jpg')),grid,[cv2.IMWRITE_JPEG_QUALITY,96])

pics=[]
seam=[]
seq=[1,23,49,76,96,110,121,132,146,160,184,201,220,226,234,240]
nearwhite=[]
regions={'frame':np.s_[:,:],'flames':np.s_[125:796,596:1250],
         'sky':np.s_[100:620,1530:1810],'sand':np.s_[947:1040,184:674]}
first=None
delta=[]
with subprocess.Popen(['ffmpeg','-v','error','-xerror','-i',str(movie),'-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE) as p:
    def diff(x,y):
        return [np.mean(cv2.absdiff(x[s],y[s])) for s in regions.values()]
    for i in range(1,241):
        im=np.frombuffer(p.stdout.read(1920*1080*3),np.uint8).reshape(1080,1920,3)
        if i in seq:pics.append(im)
        if i in (239,240,1,2):seam.append(im)
        if i in (1,52,118,133,146,203,240):
            cv2.imwrite(str(out/f'Crosswind_{i:03d}.jpg'),im,[cv2.IMWRITE_JPEG_QUALITY,98])
        nearwhite.append(cv2.countNonZero(cv2.inRange(im,(251,251,251),(255,255,255)))/2073600.)
        if first is None:first=im
        else:delta.append(diff(prev,im))
        prev=im
    assert not p.stdout.read(1) and p.wait()==0
delta=np.array([diff(prev,first)]+delta)
for name,v in zip(regions,delta.T):
    around=np.r_[v[1:7],v[-6:]]
    print(name,'seam, neighbors range, median, p95, peak:',np.round([v[0],around.min(),around.max(),np.median(v),np.percentile(v,95),v.max()],3))
print('Decoded 240 frames, peak near-white percentage',100*max(nearwhite))
tiles(pics,'Sequence',4,450)
tiles(seam[2:]+seam[:2],'Seam',2,640)
