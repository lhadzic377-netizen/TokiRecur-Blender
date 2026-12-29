from flight import *
import soundfile as sf,subprocess
sr=48000
n=F[-1]*(sr//fps)
track=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',music['audio']['path'],'-ar','48000','-ac','2','-f','f32le','-']),'f').reshape(-1,2)
assert len(track)<=n and n-len(track)<4800
x=np.pad(track,((0,n-len(track)),(0,0)))
# Keep the supplied music intact and shape only the quieter aircraft stem around the musical space.
from scipy import signal
rng=np.random.default_rng(622)
jets=np.zeros_like(x)
def noise(t,l,h):
    a=signal.sosfilt(signal.butter(3,(l,h),fs=sr,btype='bandpass',output='sos'),rng.normal(size=len(t)))
    return a/np.std(a)
def put(start,duration,amp,pan,depth):
    t=np.arange(round(sr*duration))/sr;u=t/duration
    drift=np.tanh((u-.48)*5.13)
    f=noise(t,33,147)*.497+noise(t,184,869)*.289+noise(t,956,6953)*.119
    for a,h in [(.116,165),(.038,785),(.016,1452)]:
        f+=a*np.sin(np.cumsum(h*(1.-.289*drift)*depth)*2*pi/sr)
    envelope=np.sin(pi*u)**2
    i=round(start*sr)
    jets[i:i+len(t)]+=np.c_[np.sqrt(1-pan*drift),np.sqrt(1+pan*drift)]*(f*amp*envelope)[:,None]
for t,d,amp in [(4.1,6,.026),(9.68,4.3,.047),(14.38,3.7,.031),(19,5,.046),(23,3.62,.054),(27.9,4.5,.034),(33.45,4.3,.045),(37.56,3.67,.044),(47.23,4.56,.038),(54,5.1,.051),(61.2,4.84,.04),(66.02,3.77,.042),(71,4.8,.046),(80.52,4.5,.031),(85.28,4.66,.038),(90.21,6.3,.044),(96.7,5.1,.037),(101.94,4.68,.043),(108.3,5.68,.052),(117.15,6.7,.062),(122.6,4.9,.036),(130.81,7.41,.053),(140.45,4.3,.026),(149.3,6.75,.024),(157.17,4.62,.02)]:
    put(t-d*.48,d,amp,(-1)**round(t)*.79,rng.uniform(.76,1.21))
for j in range(5):put(cuts[11]+.41*j,3.6,.023,(-1)**j*.73,.82+.073*j)
jets*=min(1.,.178/(abs(jets).max()+1e-6))
mix=x+jets
gain=min(.91/np.max(abs(mix)),.16/mix.std())
for label,data in [('Arena',mix),('The Great Arena',x),('Jets',jets)]:
    sf.write(out/(label+'.wav'),data*gain,sr,subtype='PCM_24')
print(len(track)/sr,n/sr,'seconds, gain',gain,'corr',np.corrcoef(x[:,0],mix[:,0])[0,1])
