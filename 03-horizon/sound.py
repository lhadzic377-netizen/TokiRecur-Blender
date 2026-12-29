from staging import *
import soundfile as sf
from scipy import signal
sr=48000
rng=np.random.default_rng(78)
song,rate=sf.read(home/'Arena/The Great Arena.wav')
assert rate==sr
score=song[int(37.0*sr):int(79.*sr)]
def clock(t):return np.arange(round(sr*t))/sr
def noise(t,f,g):
    v=signal.sosfilt(signal.butter(3,(f,g),fs=sr,btype='bandpass',output='sos'),rng.standard_normal(len(t)))
    return v/np.std(v)
def osc(hz):return np.sin(2*np.pi*np.cumsum(hz)/sr)
t=clock(seconds)
bed=np.zeros_like(score)
def put(x,start,pan):
    n=round(start*sr)
    bed[n:n+len(x)]+=np.stack((np.sqrt(1-pan)*x,np.sqrt(1+pan)*x),axis=1)
for s in [-1,1]:
    wash=noise(t,60,560)*.015+noise(t,370,3700)*.007+noise(t,2400,8600)*.005
    rumble=noise(t,23,81)*.02+osc(45+.46*np.sin(t*2)+s*.29)*.008
    put((wash*(.767+.24*np.sin(t*2.67+s))+rumble)*np.interp(t,[0,8,14,17,22,35,39,42],[.7,1.21,1.05,.31,.49,.26,.6,.48]),0,s*.87)
    blade=(.35+.65*np.cos(t*2*pi*14.7+s)**6)*noise(t,52,225)
    put(blade*np.interp(t,[0,8,14,19,23,27,32,37,42],[.004,.01,.022,.003,.008,.016,.007,.002,.003]),0,.69*s)
for at,d,pan,gain in [(14.36,4.2,-.42,.051),(17.1,5.6,.61,.077),(23.42,10.76,.12,.131),(27.31,6.8,-.53,.089),(29.63,6.31,.7,.108),(32.13,6.31,-.59,.13),(35.57,5.124,.41,.066)]:
    u=clock(d);q=np.tanh((u/d-.47)*5.83)
    roar=noise(u,39,149)*.504+noise(u,184,795)*.251+noise(u,740,6550)*.147
    roar+=.097*osc(219-101*q)+.052*osc(671-219*q)
    put(roar*np.sin(pi*u/d)**1.72*gain,at,q*pan)
fade=ramp(t/.916)*ramp((seconds-t)/2.477)
score*=fade[:,None]
bed*=fade[:,None]
combined=score+bed
gain=min(.825/np.max(abs(combined)),.15/np.std(combined))
for title,x in [('Horizon',combined),('Ocean and flight',bed),('Score',score)]:
    sf.write(P/(title+'.wav'),gain*x,sr,subtype='PCM_24')
    print(title,'level',round(np.std(x)*gain,4),'peak',round(abs(x).max()*gain,4))
