from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
P=Path(__file__).parent
cache=P/'cache'
rng=np.random.default_rng(7805)
# Two independent deep-water spectra, sampled with continuous phase interpolation in the shader.
def waves(size,L,seed):
    k=2*np.pi*np.fft.fftfreq(size,L/size)
    x,y=np.meshgrid(k,k);m=np.hypot(x,y);m[0,0]=1
    d=(.81*x+.586*y)/m
    p=np.exp(-1/(m*L*.088)**2)*(d*d+.085)/(m**3.88)*np.exp(-.75*(m*L/size)**2)
    p[0,0]=0.
    z=(rng.normal(size=m.shape)+1j*rng.normal(size=m.shape))*np.sqrt(p)
    z*=np.where(d>0,1.,.153)
    h=np.fft.ifft2(z).real
    z/=h.std()
    fields=[np.fft.ifft2(q*z).real for q in [1,1j*x,1j*y,m]]
    result=np.stack([f/f.std() for f in fields],axis=2)
    np.save(cache/f'Spectrum{seed}.npy',np.clip(.5+result*.109,0,1).astype('f2'))
for i,L in enumerate([327,97,26,8]):waves(1024,L,i)
# Weathered anti-slip paint with localized abrasion and exposed aggregate.
im=np.array(Image.open(P/'FlightDeck.png').convert('RGB'),dtype='f')
h,w=im.shape[:2]
x=np.linspace(-164,164,w,dtype='f')[None,:];y=np.linspace(43,-43,h,dtype='f')[:,None]
def noise(a,b):return np.asarray(Image.fromarray(rng.normal(size=(b,a)).astype('f')).resize((w,h),Image.Resampling.BICUBIC))
tire=y-(10+x*.129)
wear=np.exp(-.5*((x+82)/26)**2)*np.exp(-.5*(tire/4.5)**2)
grit=noise(360,265)*1.85+noise(92,37)*2.94+noise(47,492)*.978
im*=np.clip(1+grit[:,:,None]*.018,.42,1.32)
im*=1.-np.clip(wear*(.173+noise(92,794)*.071),0,.41)[:,:,None]
shade=np.exp(-np.maximum(0.,abs(x+54)-12)/2.7-np.maximum(0.,abs(y+25)-5.56)/1.51)
im*=1.-.41*shade[:,:,None]
Image.fromarray(np.clip(im,0,255).astype('uint8')).save(P/'FlightDeck.png',compress_level=2)
