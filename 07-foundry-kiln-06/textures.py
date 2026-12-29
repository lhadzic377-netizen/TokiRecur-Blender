from pathlib import Path
import numpy as np,cv2,random
from PIL import Image
P=Path(__file__).parent
rng=np.random.default_rng(937)
rnd=random.Random(16)
N=4096
cv2.setNumThreads(5)
def noise(x,y=None):
    a=rng.standard_normal((y or x,x),dtype='f')
    return cv2.resize(a,(N,N),interpolation=cv2.INTER_CUBIC)
def grit():
    cuts=np.zeros((N,N),np.uint8)
    for j in range(1150):
        x,y=rnd.randrange(N),rnd.randrange(N)
        a=rnd.uniform(-3,3)
        length=rnd.uniform(28,481)
        n=rnd.choice([1,1,2,2,4,6])
        for k in range(n):
            ang=a+rnd.uniform(-.056,.056)
            w=rnd.choice((1,1,2,2,3,5))
            ox=x+rnd.randrange(-17,18);oy=y+rnd.randrange(-17,18)
            dx,dy=np.cos(ang),np.sin(ang)
            d=length*rnd.uniform(.35,1.)
            for i in range(9):
                if rnd.random()>.091:
                    xa=ox+d*dx*i/9;ya=oy+d*dy*i/9
                    cv2.line(cuts,(int(xa),int(ya)),(int(xa+d*dx/9),int(ya+d*dy/9)),rnd.randint(75,255),w,cv2.LINE_AA)
    fine=noise(N)
    mottling=.32*noise(8)+.208*noise(37)+.16*noise(112)+.13*noise(329)+.105*noise(938)+.07*fine
    streaks=.139*noise(340,6)+.094*noise(1722,53)+.067*noise(177,17)
    grunge=noise(39)*.31+noise(160)*.23+noise(937)*.234+fine*.18
    scratch=cuts.astype('f')/255
    for i in range(373):
        x,y=rnd.randrange(N),rnd.randrange(N)
        r=rnd.randrange(12,106)
        a=slice(max(0,y-r),min(N,y+r));b=slice(max(0,x-r),min(N,x+r))
        Y,X=np.ogrid[a,b]
        h=1-((Y-y)**2+(X-x)**2)/r**2
        grunge[a,b]+=np.clip(h,0,1)*rnd.uniform(.15,1.59)
    coat=.459+.356*mottling+.324*streaks+.04*fine-.29*scratch
    rough=.509+.286*grunge+.19*streaks+.092*mottling+.31*scratch
    wear=.129+.148*grunge+.12*streaks+scratch*.775+.081*mottling
    a=np.stack((coat,rough,wear),axis=-1)
    Image.fromarray(np.clip(a*255,0,255).astype('uint8')).save(P/'MillScale_4K.png',compress_level=2)
def slab():
    t=noise(7)*.24+noise(32)*.22+noise(114)*.21+noise(412)*.169+noise(937)*.152+noise(N)*.187
    aggregate=noise(768)*.26+noise(1703)*.28+noise(N)*.237
    oil=noise(17)*.42+noise(63)*.19+noise(211)*.12+t*.13
    marks=np.zeros((N,N),np.uint8)
    for j in range(87):
        x,y=rnd.randrange(N),rnd.randrange(N)
        angle=rnd.uniform(0,6.3)
        for m in range(rnd.randrange(20,160)):
            a=angle+rnd.uniform(-.82,.82)
            n=rnd.randrange(4,25)
            u,v=int(x+n*np.cos(a)),int(y+n*np.sin(a))
            cv2.line(marks,(x,y),(u,v),rnd.randint(56,192),rnd.choice((1,2,3)),cv2.LINE_AA)
            x,y=u,v
    fiss=marks.astype('f')/255.
    a=np.stack((.477+.376*t+.176*aggregate-fiss,.566+.47*oil,.511+.417*aggregate+.169*t-.65*fiss),axis=-1)
    Image.fromarray(np.clip(a*255,0,255).astype('uint8')).save(P/'Foundry_floor_4K.png',compress_level=2)
grit();slab()
