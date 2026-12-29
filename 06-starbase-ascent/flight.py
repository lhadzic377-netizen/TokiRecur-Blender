from pathlib import Path
from math import pi,sin,cos,exp
import numpy as np
P=Path(__file__).parent
cache=P/'cache'
fps=48
seconds=20
N=seconds*fps
origin=np.array([166.,-712.,14.6])
distance=np.linalg.norm(origin[:2])
def ramp(t,a,b):
    q=min(1,max(0,(t-a)/(b-a)))
    return q*q*(3-2*q)
def height(t):
    u=max(0,t-3.72)
    return 19.58+1.84*u*u+.046*u**3
def flame(t):
    return ramp(t,1.76,2.39)*(.96+.024*sin(27.3*t)+.015*sin(41.14*t))
def cloudshape(t):
    x=.042+1.159*(1-exp(-max(t-1.77,0)*.317))
    z=.045+1.136*(1-exp(-max(t-1.81,0)*.394))
    return x,.112+.879*x,z
def camera(t):
    h=height(t)
    if t<4.72:
        w=186.+6.12*t;cx=-7.1;cz=39.3+.93*t
    elif t<12.4:
        w=356.+49*ramp(t,5.86,12.4)
        cx=-7.+5.6*ramp(t,7.,12.4)
        cz=78+.27*(t-4.72)+max(h-28,0)*ramp(h,28,69)-11*ramp(h,55,140)
    elif t<16.3:
        w=179.+18.5*(t-12.4);cx=-.58
        cz=h+18+59*ramp(t,12.67,16.06)
    else:
        w=521.+162*ramp(t,16.3,20);cx=2+13*ramp(t,16.3,20)
        cz=h+12.-13*ramp(t,16.3,20)
    amp=(.032+.158*ramp(t,1.86,2.61))*exp(-max(0,t-4.6)*.238)+.031
    cx+=amp*(sin(t*23.22)+.38*sin(t*31.89)+.77*sin(6.431*t))
    cz+=amp*(.55*sin(t*19.1)+sin(t*14.66)+.43*sin(47.21*t))
    return w,cx,cz
def bake():
    np.save(cache/'keys.npy',[[height(t),flame(t),*cloudshape(t),*camera(t)] for t in np.arange(N)/fps])
    print([(round(t,1),round(height(t),2),np.round(camera(t),1).tolist()) for t in [0,2.5,4.8,7.5,9,10,11,12.39,12.4,16.3,20]])
if __name__=='__main__':bake()
