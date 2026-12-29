from pathlib import Path
import numpy as np, json
from math import sin,cos,pi,radians
P=Path(__file__).parent
cache=P/'cache'
home=P.parents[1]/'Skyline'
archive=P.parents[1]/'ReferenceFleet/ReferenceFleet-Cirrus.blend'
assets=['Lightning','Frost','J20','Typhoon','Rafale','Carrier','Obsidian','Heli','Cirrus','Rotor','Argent','Meridian','Boreal']
centers=[7.64,10.,10.3,7.98,7.67,0,11.3,0,7.8,0,9.43,7.47,10.96]
fps=48
seconds=42
N=seconds*fps
cuts=[0,7,13,18,23,32,38,42]
titles=['First light','Port galleries','The escort','Spirit','Fleet portrait','Crossing the bow','The wake']
def unit(v):return v/np.linalg.norm(v)
def ramp(q):
    t=np.clip(q,0,1)
    return t*t*(3-2*t)
def rotation(angle,axis=2):
    a=np.eye(4);i=(axis+1)%3;j=(axis+2)%3
    a[i,i]=a[j,j]=cos(angle);a[i,j]=-sin(angle);a[j,i]=sin(angle)
    return a
def shift(x,y,z):
    m=np.eye(4);m[:3,3]=[x,y,z]
    return m
def view(eye,target,roll=0):
    d=unit(np.subtract(eye,target));right=unit(np.cross((0,0,1),d))
    m=np.eye(4);m[:3,:3]=np.stack([right,np.cross(d,right),d])
    return rotation(roll)@m@shift(*-np.asarray(eye))
def shot(t):return int(np.searchsorted(cuts,t,side='right')-1)
def camera(t):
    a=shot(t);u=(t-cuts[a])/(cuts[a+1]-cuts[a]);w=ramp(u)
    x=84*(t-29)
    if a==0:
        angle=.438+.635*u
        return view((451*cos(angle),451*sin(angle),162-75*w),(21-22*w,0,16)),1.339-.205*w
    if a==1:
        return view((-151+164*u,-117-9*w,61-19*u),(-63+39*u,-17,35-9*w)),1.055-.366*w
    if a==2:
        return view((x-365,-86,216+41*w),(x-65,1,102),.027-.058*w),.674+.04*w
    if a==3:
        return view((x-141+17*u,-33+63*u,148+25*u),(x-72,0,96),-.061+.107*w),1.29-.145*w
    if a==4:
        return view((1496-20*u,157-107*w,20+9*u),(0,2,66+10*w)),5.07-1.054*w
    if a==5:
        return view((x-198-44*w,17+38*u,393+51*w),(x-83,0,113),-.056+.138*u),.714+.071*w
    return view((-377-51*w,208+93*u,162+31*u),(-14,0,11)),1.216+.028*w
def vessel(t):return shift((t-21)*8,0,0)
def aircraft(t):
    x=84*(t-29)
    parts=[(5,np.eye(4),'CVN 78 | Showcase hull')]
    for i,(slot,typ) in enumerate([(0,8),(-1,10),(1,0),(-2,11),(2,1),(-3,12),(3,2),(-4,3),(4,4)]):
        u=abs(slot)
        transform=shift(x-37*u,slot*(32.+1.24*sin(t*.24)),139-6.26*u+.83*sin(.59*t+i),)@rotation(pi)@rotation(.041*sin(.894*t+i*.28)+slot*.011,0)@shift(-centers[typ],0,0)
        parts.append((typ,transform,'Chevron %02d'%(i+1)))
    bank=.239*sin((t-18)*.573)*np.exp(-((t-20.3)/3.15)**2)+.035*sin(.55*t)
    wing=shift(x-69,0,96+1.04*sin(.43*t))@rotation(pi)@rotation(bank,0)@shift(-centers[6],0,0)
    parts.append((6,wing,'B-2 Spirit | Center'))
    for sign in [-1,1]:
        h=shift(4.+(t-29)*6.3,sign*(96+3.3*sin(t*.321)),36+sign*1.07+1.07*cos(t*.81+sign))@rotation(-.014*sign)@rotation(.036,1)
        parts.append((7,h,'Flank %d'%sign))
        parts.append((9,h@shift(.343,0,2.973)@rotation(t*16.5),f'Rotor {sign}'))
        parts.append((9,h@shift(-10.153,-.229,3.432)@rotation(pi/2,0)@rotation(t*26.4)@np.diag([.184,.184,.184,1.]),f'Tail rotor {sign}'))
    for n,(tx,ty,deg) in enumerate([(-141,15,75),(-123,16,75),(-99,22,84),(-78,26,85),(-57,26,85),(-36,27,85),(-15,27,85),(7,30,83),(28,31,83),(49,28,83),(-137,-21,-86),(-112,-24,-86),(-90,-24,-86),(-22,-25,-86),(1,-25,-86),(22,-25,-86)]):
        typ=[0,4,0,4][n%4]
        parts.append((typ,shift(tx,ty,20.15)@rotation(radians(deg))@shift(-centers[typ],0,0),f'Parked {n:02}'))
    return parts
if __name__=='__main__':
    np.save(cache/'motion.npy',[[p[1] for p in aircraft(n/fps)] for n in range(N)])
    np.save(cache/'views.npy',[camera(n/fps)[0] for n in range(N)])
    np.save(cache/'lens.npy',[camera(n/fps)[1] for n in range(N)])
    (cache/'roles.json').write_text(json.dumps([(a,b) for a,_,b in aircraft(0)]))
