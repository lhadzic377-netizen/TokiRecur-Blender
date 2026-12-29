from pathlib import Path
import numpy as np
from math import pi,cos,sin,radians
P=Path(__file__).parent
home=P.parent/'Skyline'
cache=P/'cache'
assets=['Lightning','Frost','J20','Typhoon','Rafale','Carrier','Twin','Heli','Spinner','Rotor']
centers=[7.64,10,10.3,7.98,7.67]
fps=48
seconds=42
N=seconds*fps
cuts=[0,8,15,22,33,38,42]
titles=['The bow','Island and flight deck','Approach','Fleet portrait','Over the deck','Open water']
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
# All shot coordinates are in the moving ship's frame, with Z up.
def camera(t):
    a=shot(t);u=(t-cuts[a])/(cuts[a+1]-cuts[a]);w=ramp(u)
    if a==0:
        angle=.551+.583*u
        return view((446*cos(angle),446*sin(angle),156-46*w),(11,0,12)),1.191-.135*w
    if a==1:
        return view((-153+162*u,-126+29*u,64-27*u),(-53+32*u,-18,37-9*w)),.982-.327*w
    if a==2:
        x=84*(t-29)
        return view((x-289,-132,161+25*w),(x-34,3,87-7*u),.033-.06*w),.738+.094*u
    if a==3:
        return view((1440-74*u,174-64*w,19.1+3.6*u),(0,0,54+14*w)),5.37-.994*w
    if a==4:
        x=84*(t-29)
        return view((x+68,184-37*u,166+43*w),(x-38,0,98),.081*u),.827
    return view((-383-77*u,186+87*u,149+33*u),(-17,0,11)),1.148+.115*w
def vessel(t):return shift((t-21)*8,0,0)
def aircraft(t):
    x=(t-29)*84
    parts=[(5,np.eye(4),'CVN 78 | Showcase hull')]
    for i,(slot,typ) in enumerate([(0,0),(-1,1),(1,1),(-2,2),(2,2),(-3,3),(3,3)]):
        u=abs(slot)
        transform=shift(x-39*u,slot*33.1,113-6.97*u+1.25*sin(t*.43+.42*i))@rotation(pi)@rotation(.027*sin(.8*t+.317*i),0)@shift(-centers[typ],0,0)
        parts.append((typ,transform,'Chevron %02d'%(i+1)))
    transport=shift((t-29)*73-67,0,82.3+1.09*sin(.71*t))@rotation(.021*sin(.718*t),0)
    parts.append((6,transport,'Center | Twin prop'))
    for sign in [-1,1]:
        parts.append((8,transport@shift(4.36,4.16*sign,.574)@rotation(t*7.74*sign,0),f'Propeller {sign}'))
        h=shift(4.+(t-29)*6.3,sign*(80+3.3*sin(t*.321)),36+sign*1.07+1.07*cos(t*.81+sign))@rotation(-.014*sign)@rotation(.036,1)
        parts.append((7,h,'Flank %d'%sign))
        parts.append((9,h@shift(.343,0,2.973)@rotation(16.5*t),f'Rotor {sign}'))
        parts.append((9,h@shift(-10.153,-.229,3.432)@rotation(pi/2,0)@rotation(t*26.4)@np.diag([.184,.184,.184,1.]),f'Tail rotor {sign}'))
    for n,(tx,ty,deg) in enumerate([(-141,15,75),(-123,16,75),(-99,22,84),(-78,26,85),(-57,26,85),(-36,27,85),(-15,27,85),(7,30,83),(28,31,83),(49,28,83),(-137,-21,-86),(-112,-24,-86),(-90,-24,-86),(-22,-25,-86),(1,-25,-86),(22,-25,-86)]):
        typ=[0,4,0,4][n%4]
        parts.append((typ,shift(tx,ty,20.15)@rotation(radians(deg))@shift(-centers[typ],0,0),f'Parked {n:02}'))
    return parts
if __name__=='__main__':
    import json
    np.save(cache/'motion.npy',[[p[1] for p in aircraft(n/fps)] for n in range(N)])
    np.save(cache/'views.npy',[camera(n/fps)[0] for n in range(N)])
    np.save(cache/'lens.npy',[camera(n/fps)[1] for n in range(N)])
    (cache/'roles.json').write_text(json.dumps([(a,b) for a,_,b in aircraft(0)]))
    print(len(aircraft(0)),N)
