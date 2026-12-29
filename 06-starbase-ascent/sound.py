import numpy as np
from scipy import signal,ndimage
import soundfile as sf
from flight import *
R=48000
n=seconds*R
rng=np.random.default_rng(31416)
T=np.arange(n)/R
def noise(lo,hi):
    x=signal.sosfilt(signal.butter(3,(lo,hi),fs=R,btype='bandpass',output='sos'),rng.standard_normal(n))
    return x/x.std()
def env(keys):
    return np.interp(T,*np.array(keys).T)
def curve(start,span):
    u=np.clip((T-start)/span,0,1)
    return u*u*(3-2*u)
def oscillate(f):return np.sin(2*pi*np.cumsum(f)/R)
def swell(start,rate):
    return np.exp(-np.maximum(T-start,0.)*rate)*curve(start,.016)
def pattern(nps):
    return np.interp(T,np.arange(0,seconds+1,1/nps),rng.standard_normal((seconds+1)*nps))
bed=np.zeros((n,2))
ign=curve(1.81,.76)
energy=ign*env([(0,.96),(2.29,.91),(2.78,.68),(3.82,1.09),(4.71,1.17),(5,.947),(6.69,1.061),(8.21,1.14),(10.8,1.023),(12.38,.886),(12.51,1.048),(15.56,.917),(16.3,.862),(16.65,.69),(19.7,.527)])
flutter=np.clip(1.+.141*pattern(6)+.087*pattern(23)+.05*pattern(62),.58,1.42)
pressure=noise(19,71)*.72+noise(58,139)*.254
thunder=np.tanh(pressure*1.63+.11*noise(46,266))
crush=noise(63,277)
wave=oscillate(42+pattern(2)*1.2+2.31*np.sin(T*6.1))*.12
low=(.386*pressure+.571*thunder+.293*crush+wave)*flutter
strike=.78*swell(1.978,1.33)+.83*swell(3.806,2.04)+.35*swell(4.09,3.7)+.52*swell(12.377,2.61)
sub=oscillate(28+46*strike)*strike
rolling=noise(30,126)*(.118+.158*strike)
for i,pan in enumerate([-1,1]):
    water=(noise(83,389)*.012+noise(476,2965)*.006)*(.65+.163*np.sin(T*3.35+pan*.7))*(1.-.83*ign)
    wind=.008*noise(26,88)+.003*noise(246,661)
    hiss=noise(480,6105)*.015*(.5+.44*np.sin(T*3.21+pan*.45))*(1-curve(2.4,.3))
    start=noise(126,1537)*.035*curve(1.61,.61)*(1-curve(2.33,.577))
    amp=np.clip(1.+.17*pattern(9)+.083*pattern(32),.411,1.79)
    halo=noise(80,310)*.29+noise(195,1060)*.205+noise(894,4630)*.096+noise(4950,13132)*.038
    crackle=np.zeros(n)
    for pos in rng.uniform(1.997,18.1,980):
        j=round(pos*R)
        d=np.arange(round(rng.uniform(.016,.142)*R))/R
        crackle[j:j+len(d)]+=np.exp(-d*rng.uniform(41,205))*rng.normal(size=len(d))*rng.uniform(.06,.38)
    crackle=signal.sosfilt(signal.butter(2,(170,9873),fs=R,btype='bandpass',output='sos'),crackle)
    direct=(low+halo*amp*flutter+.746*crackle*flutter+.147*sub)*energy
    direct+=strike*(noise(32,124)*.296+.172*noise(92,600)+.095*noise(851,3153))
    echo=signal.sosfilt(signal.butter(2,1216,fs=R,output='sos'),direct)
    for delay,vol in [(.136+pan*.011,.16),(.318+pan*.028,.084),(.588-pan*.019,.075)]:
        direct+=np.roll(echo,int(delay*R))*vol*curve(1.96,.43)
    bed[:,i]=np.tanh(direct*1.19)*.426+rolling*energy*.36+wind+water+hiss+start
bed=signal.sosfilt(signal.butter(3,22,fs=R,btype='highpass',output='sos'),bed,axis=0)
bed*=((1.-curve(18.451,1.53))*curve(.0,.357))[:,None]
bed=.867*np.tanh(bed*.97)
print('peak',np.max(abs(bed)),'rms',np.std(bed))
sf.write(P/'Ascent.wav',bed,R,subtype='PCM_24')
