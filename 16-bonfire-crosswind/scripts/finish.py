"""Linear compositing of Cycles light transport, GPU volume rays, and shutter trails."""
from wood import *
import cv2,sys,time
cv2.setNumThreads(8)
W,H=1920,1080
plates=TMP/'basis'
dst=TMP/'frames'
dst.mkdir(exist_ok=True)
lighting=np.load(ROOT/'maps/lighting.npz')
power=lighting['power'].astype('f')
sparks=cinders(lighting['sparks'])
Z=np.load(plates/'depth.npy')
def load(name):
    return np.ascontiguousarray(cv2.imread(str(plates/(name+'.hdr')),-1)[:,:,::-1])
dark=load('unlit')
basis=np.array([load(f'{i:02d}') for i in range(18)])
yy,xx=np.indices((H,W),dtype='f')
vignette=np.clip(1-.34*((xx-960)**2+(yy-540)**2)/1100000,.58,1)
noise=np.random.default_rng(1907).normal(size=(6,96,160)).astype('f')

def streaks(k):
    res=np.zeros((H,W,3),'f')
    for _,x,y,z,vx,vy,vz,r,age in sparks[sparks[:,0]==k]:
        hot=(1-age**2.6)*min(1,(2.88-z)*3.4)
        if hot<.014:continue
        distance=7.95+y
        u,v=960+(x+.084)*2400/distance,540+.104*2400-(z-.38)*2400/distance
        if not (3<u<W-3 and 3<v<H-3) or Z[int(v),int(u)]<distance:continue
        sx,sy=(vx-(x+.084)*vy/distance)*6.2/distance,-(vz-(z-.38)*vy/distance)*6.2/distance
        sigma=max(.37,r*2400/distance*1.12)*hot**.18
        n=round(3.5+max(abs(sx),abs(sy))+sigma*3)
        i,j=int(u),int(v)
        box=np.s_[max(j-n,0):j+n+1,max(i-n,0):i+n+1]
        dx,dy=xx[box]-u,yy[box]-v
        t=np.clip((dx*sx+dy*sy)/max(.02,sx*sx+sy*sy),-1,1)
        b=((dx-sx*t)**2+(dy-sy*t)**2)
        w=np.exp(-b/(2*sigma**2))*(1-.51*t**2)
        gain=hot**1.54*min(25.,r*5150)/(1+.21*np.hypot(sx,sy))
        res[box]+=w[...,None]*np.float32([gain,gain*(.08+.38*hot**2),gain*.028*hot])
    return res

def lens(f):
    start=time.monotonic()
    k=f-1
    burn=np.load(TMP/'flames'/f'{f:03d}.npy').astype('f')
    phase=k*TAU/240
    motion=np.zeros_like(xx)
    for q in (0,1):
        t=phase+q*np.pi
        cloud=noise[q*4]*np.sin(2*t)+noise[q*4+1]*np.cos(2*t)
        n=cv2.remap(cloud,xx*(160/W),yy*(96/H),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
        motion+=np.roll(n,-9*k,axis=0)*(.5-.5*np.cos(t))
    frame=dark.copy()
    for weight,illum in zip(power[k]*521/50,basis):cv2.scaleAdd(illum,float(weight),frame,dst=frame)
    a=burn[:,:,0]
    area=cv2.GaussianBlur(cv2.resize(a,(240,135)),(0,0),4)
    heat=np.clip(cv2.resize(area,(W,H))*2,0,1)
    distort=motion*heat*.85
    burn=cv2.remap(burn,xx+distort,yy+np.roll(distort,12,1)*.45,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    frame*=burn[:,:,3:]
    emission=burn[:,:,:3]
    sharp=cv2.GaussianBlur(emission,(0,0),3.5)
    frame+=np.maximum(.22*emission,emission+.85*(emission-sharp))+streaks(k)
    hi=np.maximum(frame-.74,0)
    frame+=cv2.GaussianBlur(hi,(0,0),2.05)*.13
    for s,weight in [(4,.054),(12,.034),(32,.017)]:
        down=cv2.resize(hi,(W//s,H//s),interpolation=cv2.INTER_AREA)
        frame+=cv2.resize(cv2.GaussianBlur(down,(0,0),3.4),(W,H))*np.float32([weight,weight*.70,weight*.51])
    frame*=vignette[...,None]
    frame+=np.float32([.0065,.006,.0085])
    # Soft shoulder: keep red-orange edges saturated until the core reaches white.
    u=frame*1.16
    out=(u*(2.51*u+.03))/(u*(2.43*u+.59)+.14)
    out=np.minimum(out,.958)+.04*(1.-np.exp(-np.maximum(out-.958,0)*14))
    shape=np.clip(out,0,1)**.48
    grain=np.random.default_rng(f+802).normal(0,.0042,(H,W,1)).astype('f')
    result=np.uint8(255*np.clip(shape+grain,0,1))
    path=dst/f'cw_{f:04d}.png'
    assert cv2.imwrite(str(path),result[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])
    print(f'{f}: {time.monotonic()-start:.3f}s  white={np.mean(result.min(2)>248):.6f}',flush=True)
    if sys.argv[1]!='all':cv2.imwrite(str(ROOT/'preview'/f'grade_{f:03d}.jpg'),result[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,97])

for f in (range(1,241) if sys.argv[1]=='all' else map(int,sys.argv[1:])):lens(f)
