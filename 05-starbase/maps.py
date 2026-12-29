from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
P=Path(__file__).parent
rng=np.random.default_rng(471)
cv2.setNumThreads(5)
def noise(w,h,W=4096,H=4096):
    return cv2.resize(rng.standard_normal((h,w),dtype='f'),(W,H),interpolation=cv2.INTER_CUBIC)
def png(file,channels):
    a=np.stack(channels,axis=2)
    Image.fromarray(np.clip(a*255,0,255).astype('uint8')).save(P/file,compress_level=3)
S=4096
def steel():
    grain=noise(4096,4096)
    ring=noise(6,112)*.064+noise(31,61)*.038+noise(7,808)*.018
    streak=noise(1693,126)*.032+noise(475,22)*.047+noise(160,9)*.061
    coarse=noise(24,39)*.13+noise(51,128)*.05
    pigment=.54+ring+streak+coarse+grain*.029
    rough=.477+coarse*.812+ring+streak*.557+grain*.067
    height=.47+.041*grain+.24*ring+.063*streak+.1*coarse
    for n in range(0,S,128):
        pigment[n:n+3]*=.697;rough[n:n+4]+=.16;height[n:n+3]+=.176
        height[n+3:n+6]-=.073
        m=int(rng.integers(500,3144))
        pigment[n:n+128,m:m+3]*=.743;height[n:n+128,m:m+3]+=.18
        pigment[n:n+128]+=rng.uniform(-.066,.066)
    png('Rolled_steel.png',[pigment,rough,height])
def tile():
    w=64;h=74
    img=Image.new('RGB',(4096,4096),(24,89,38))
    d=ImageDraw.Draw(img)
    for i in range(-1,151):
        for j in range(-1,66):
            x=(j+(i%2)*.5)*w;y=i*4096/144
            r=36.77
            pts=[(x+np.sin(k*np.pi/3)*r,y+np.cos(k*np.pi/3)*r) for k in range(6)]
            c=rng.integers(-17,17)
            d.polygon(pts,fill=(126+c,146+c,148+c//2),outline=(50,165,70),width=1)
    a=np.array(img,dtype='f')/255.
    a[:,:,:2]+=noise(4096,4096)[:,:,None]*.026
    png('Thermal_tiles.png',a.transpose(2,0,1))
def sky():
    w=8192;h=w//2
    # Latitude-longitude sky, with a directional low-sun gradient and high cirrus.
    field=rng.random((1536,1536),dtype='f')-.5
    col=np.zeros((h,w,3),'f')
    u=(np.arange(w,dtype='f')/w-.5)*np.pi*2
    for j in range(0,h,96):
        lat=(.5-np.arange(j,min(j+96,h),dtype='f')[:,None]/h)*np.pi
        x=np.cos(lat)*np.cos(u);y=-np.cos(lat)*np.sin(u);z=np.sin(lat)
        sun=np.clip((.843*x+.39*y+.367*z),0,1)
        def rgb(k):return np.array(k,dtype='f')
        horizon=rgb([1.15,.777,.604])+sun[:,:,None]**4*rgb([.687,.306,.105])
        grad=1.-np.exp(-np.maximum(z,0)*5.16)
        base=horizon*(1-grad[:,:,None])**1.3+rgb([.049,.198,.512])*grad[:,:,None]
        base+=rgb([.58,.31,.161])*sun[:,:,None]**17
        a=x/(.045+np.maximum(z,0));b=y/(.045+np.maximum(z,0))
        def val(a,b):return cv2.remap(field,a.astype('f'),b.astype('f'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
        def fb(a,b):
            n=val(a,b)*.475
            for scale,amp in [(2.07,.254),(4.3,.162),(9.14,.105),(18.9,.067),(38,.041),(77,.025),(154,.013)]:
                n+=amp*val(scale*a+61,scale*b)
            return n
        cloud=fb(2.86*a+6.39+.972*val(a,b),b*2.69+15.87)
        thin=fb(a*1.61,b*4.06+.716*val(a*2,b*2))
        amount=np.clip((cloud+.011)*3.11,0,.79)*np.clip(z*11,.0,1)
        mist=rgb([.51,.547,.651])+rgb([.611,.472,.387])*sun[:,:,None]**2
        mist+=np.clip(.447+2.53*(cloud-val(.89*a+6.56,b*2.06+15.84)*.41),0,1)[:,:,None]*rgb([.246,.232,.193])
        base=base*(1-amount[:,:,None])+mist*amount[:,:,None]
        base+=rgb([.42,.348,.287])*np.clip((thin-.037)*2.24,0,1)[:,:,None]*np.clip(z*9.,0,1)[:,:,None]
        base+=sun[:,:,None]**512*rgb([3.,2.1,1.4])
        mask=np.clip(-z*5.,0,1)[:,:,None]
        base=base*(1-mask)+rgb([.1,.136,.169])*mask
        col[j:j+len(lat)]=base
    cv2.imwrite(str(P/'Gulf_dawn.hdr'),col[:,:,::-1])
steel()
tile()
sky()
