from pathlib import Path
import sys,json
import numpy as np
from math import pi,sin,cos,radians
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
out=Path(__file__).parent
cache=out/'cache'
home=out.parent
sys.path.insert(0,str(home))
import show as old
names,mid,tail,unit,view=old.names,old.mid,old.tail,old.unit,old.view
aspect=16/9
fps=48
music=json.loads((out/'audiomap.json').read_text())
bars=music['grid']['beats_sec'][::4]
counts=[None,4,8,12,15,20,24,28,32,36,40,44,48,52,56]
F=np.rint(np.array([0]+[bars[j] for j in counts[1:]]+[music['audio']['duration_sec']])*fps).astype(int)
F[-1]=int(np.ceil(music['audio']['duration_sec']*fps))
cuts=F/fps
seconds=cuts[-1]
titles=['Above the clouds','Inverted line','Twin screws','The cascade','Halo','Diamond bank','Braided silk','Crown burst','Rejoin','Twenty-five','The lattice','Rolling thunder','Five fans','Salute','tokirecur']
holds=[2.,2.7,4.,3.,17.8,2.,4.5,10.,2.5,2.1,1.3,1.7,6.,3.1,49.]
def scene(n):return min(len(titles)-1,np.searchsorted(F,n,side='right')-1)
def size(a):return 25 if 9<=a<=12 else 5
def smooth(t,lo=0.,hi=1.):
    q=np.clip((t-lo)/(hi-lo),0,1)
    return q**3*(10+q*(-15+6*q))
def vector(x,y,z):return np.stack(np.broadcast_arrays(x,y,z),axis=-1)
def axis(a,t):return (t-cuts[a])/(cuts[a+1]-cuts[a])
def pitch(q):return np.array([[1.,0,0],[0,cos(q),-sin(q)],[0,sin(q),cos(q)]])
# Five lanes in depth preserve the audience projection where the strokes meet.
ink_start=cuts[-2]
paper=pitch(.268)
eye=np.array([80.,3410.,4520.])
duration=160.02-ink_start
def ink_time(t):return 72+(t-ink_start)*19.29/duration
def ink_clock(q):return ink_start+(q-72)*duration/19.29
strokes=[[(ink_clock(a),ink_clock(b)) for a,b,_ in legs] for legs in old.writing]
def pen(i):
    ts=np.arange(ink_start-2,seconds+2,.0075)
    xy=old.pens[i](ink_time(ts))
    xy=gaussian_filter1d(xy,8,axis=0)
    return CubicSpline(ts,xy)
ink=[pen(i) for i in range(5)]
def pen_frame(i):
    t=np.linspace(ink_start-.85,seconds+.85,4200)
    d=2120.+(i-2)*91.+(t-149)*37
    q=vector(*((ink[i](t)-[382,49])*d[:,None]/1120.).T,-d)
    f=unit(gaussian_filter1d(unit(np.gradient(q,axis=0)),55,axis=0))
    return CubicSpline(t,f@paper.T)
orient=[pen_frame(i) for i in range(5)]
def base(t):
    return vector(120*np.sin(t*.079),3810.+113*np.sin(t*.092),11500.-128*t)
def roll5(t):
    return pi*(smooth(t,10.94,13.92)+smooth(t,15.58,19.32))
def motion(a,t,i):
    t=np.atleast_1d(t)
    k=[0,-1,1,-2,2][i%5];b=abs(k);z=t*0;bank=z
    u=axis(a,t)
    if a<=1:
        fold=smooth(t,6.04,12.18)
        p=base(t)+vector(k*(21+6*fold),-b*(4-3*fold)+z,b*(26-24*fold))
        bank=np.radians(-13+23*smooth(t,.76,6.04)-10*smooth(t,6.04,10.84))+roll5(t)
    elif a==2:
        theta=2*pi*(u*1.22-.014)
        r=(23.5 if b==1 else 54.) if b else 0.
        p=base(t)+vector(np.sign(k)*r*np.cos(theta),np.sign(k)*r*np.sin(theta),b*14+z)
        bank=theta+np.sign(k)*pi*.5 if b else 2*pi*smooth(u,.12,.87)
    elif a==3:
        p=base(t)+vector(k*24+z,k*3+z,b*19+z)
        bank=2*pi*smooth(t,cuts[a]+.32+(k+2)*.57,cuts[a]+4.11+(k+2)*.57)
    elif a==4:
        theta=2*pi*(u-.017)
        r=278.+k*32.
        p=vector(40+r*np.sin(theta),4000-r*np.cos(theta),6540+k*16+z)
        bank=z
    elif a==5:
        theta=1.05*(u-.44)
        radius=1130+k*27.
        p=vector(870-radius*np.cos(theta),3680+65*u-5*b,4680-radius*np.sin(theta)+b*28)
        bank=np.radians(34+25*np.cos(u*pi*2))
    elif a==6:
        q=2.71*pi*u+.4*pi*k
        p=vector(124*(t-cuts[a])-627-k*29,3750+53*np.sin(q),3460+k*27+z)
        bank=np.radians(49)*np.cos(q)
    elif a==7:
        q=i*2*pi/5
        r=29+286*(np.clip(u,0,1)**2.25)
        p=vector(r*sin(q),3690+r*cos(q),1680+129*(t-cuts[a]))
        bank=-((q+pi)%(2*pi)-pi)*smooth(u,.064,.473)
    elif a==8:
        q=.91*(u-.36)
        p=vector(k*(56-30*smooth(u,.04,.84)),3920-1020*np.cos(q)+880-6*b,1880-1020*np.sin(q)+21*b)
        bank=-np.sign(k)*radians(65)*np.sin(u*pi)**2
    elif a<=12:
        # The center five stay in place as four complete groups join. The four views use these same curves.
        row=[0,-1,1,-2,2][i//5]
        fold=smooth(t,88.,99.64)
        rise=smooth(t,99.64,106.8)
        fan=smooth(t,116.6,126.9)
        line=k*(28+7*fold)
        x=line+row*(124*(1-fold)+21*rise+119*fan)
        y=-b*(3-3*fold)+row*(7+7*fold+16*rise+29*fan)+k*row*5.6*fan
        depth=row*(52+12*fold+17*rise+67*fan)+b*(24*(1-fold)+23*fan)
        p=base(t)+vector(x,y,depth)
        lead=cuts[11]+.12+abs(row)*.59
        bank=(1 if row>=0 else -1)*2*pi*smooth(t,lead,lead+3.72)+np.radians(12)*np.sin(2*pi*fold)
        bank+=np.radians(row*28)*np.sin(pi*fan)
    elif a==13:
        angle=1.43*u
        p=vector(k*(29-6*smooth(u)),3650+743*(1-np.cos(angle))-4*b,-2250-743*np.sin(angle)+b*17)
        bank=-np.sign(k)*radians(57)*np.sin(pi*u)**2
    else:
        points=ink[i](t)
        d=2120.+(i-2)*91.+(t-149)*37
        xy=(points-[382.,49.])*d[:,None]/1120.
        p=eye+vector(xy[:,0],xy[:,1],-d)@paper.T
    return p,bank
def matrices(a,t,i):
    t=np.atleast_1d(t)
    p,angle=motion(a,t,i)
    v=motion(a,t+.001,i)[0]-motion(a,t-.001,i)[0]
    f=unit(v)
    if a==4:
        side=np.tile([0.,0.,1.],(len(t),1))
    elif a==14:
        # Smooth the sightline of the pen over a short interval to avoid a snap at a tight calligraphic reversal.
        f=unit(orient[i](t))
        # Parallel transport keeps the bank continuous as a stroke temporarily runs along the camera axis.
        g=f@paper
        k=np.cross(np.broadcast_to([0.,0.,-1.],g.shape),g)
        ex=np.broadcast_to([1.,0.,0.],k.shape)
        side=unit(ex+np.cross(k,ex)+np.cross(k,np.cross(k,ex))/(1.-g[:,2:]))@paper.T
        angle=.25+.215*np.sin(t*1.36+i)
    else:side=unit(np.cross(f,[0.,1.,0.]))
    lift=unit(np.cross(side,f))
    right=side*np.cos(angle[:,None])+lift*np.sin(angle[:,None])
    m=np.tile(np.eye(4),(len(t),1,1))
    m[:,:3,:3]=np.stack((-f,right,np.cross(right,f)),axis=2)
    m[:,:3,3]=p+f*(tail[i%5] if a==14 else mid[i%5])
    return m
def camera(a,t):
    u=axis(a,t);w=smooth(u)
    p=base(t)
    if a==0:
        return view(p+[66-55*w,29+39*w,-244+144*w],p+[0,-4,15],3-7*w),1.348-.398*w
    if a==1:
        return view(p+[2-12*w,11+16*w,-158+16*w],p+[0,-3,1]),1.045
    if a==2:
        return view(p+[-127-39*w,5-32*w,213+52*w],p+[0,0,41],-6+3*w),.82
    if a==3:
        return view(p+[14-23*w,132+5*w,-83+29*w],p+[0,1,17],-4+8*w),1.029
    if a==4:
        h=smooth(u,0,.495)
        center=np.array([40.,4000.,6540.])
        focus=center+(motion(a,t,0)[0][0]-center)*(1-h)
        d=569+1192*h
        return view(focus+[-d*.182,-d*.147,d],focus),1.164
    if a==5:
        theta=1.05*(u-.44)
        p=motion(a,t,0)[0][0]
        return view(p+[-33*cos(theta)+104*sin(theta),103-12*w,-33*sin(theta)-104*cos(theta)],p+[-3,-5,23],-5+9*w),1.199
    if a==6:
        p=np.array([124*(t-cuts[a])-627,3750.,3460.])
        return view(p+[13-19*w,2+22*w,287],p+[-16,0,0],4-6*w),1.024
    if a==7:
        p=np.array([0.,3690.,1680+129*(t-cuts[a])]);d=29+286*u**2.25
        return view(p+[0,-.39*d,3.91*d+51],p),.952
    if a==8:
        p=motion(a,t,0)[0][0]
        return view(p+[64-37*w,113-87*w,274-93*w],p+[0,-4,22],3.),.94
    if a==9:
        return view(p+[24+16*w,382+89*w,-353-54*w],p+[0,0,13],4-5*w),.52+.36*w
    if a==10:
        return view(p+[39-60*w,581-27*w,-302+126*w],p+[0,0,8],83-9*w),1.026
    if a==11:
        return view(p+[19-46*w,-77+68*w,-650+95*w],p+[0,1,11],-2+4*w),.956
    if a==12:
        return view(p+[-17+33*w,471+250*w,-423-183*w],p+[0,0,17],68-24*w),.887-.157*w
    if a==13:
        p=motion(a,t,0)[0][0]
        return view(p+[33-18*w,81-153*w,174+61*w],p+[0,-6,12],-4+5*w),1.059
    q=smooth(u,0,.46)
    aim=eye+paper@np.array([-392*(1-q),49*(1-q),-2120.])
    return view(eye,aim),1.135+.562*(1-q)
def smoke_spans(a,i):
    start,end=cuts[a:a+2]
    if a==14:return strokes[i]
    if a==9:return [(start+1.06,end-.83)] if i%5==0 else []
    if a==10:return []
    if a==11:return [(106.91+.56*abs([0,-1,1,-2,2][i//5]),112)] if i%5==0 else []
    if a==12:return [(116.98,125.01)] if i%5==0 or i//5==0 else []
    if a==0:return [(bars[1],end)]
    if a==3:return [(start+.29+.57*(2+old.lane[i]),end-.07)]
    if a==5:return [(start+2.392,end-.38)]
    if a==13:return [(start-.51,end-1.13)]
    return [(start-.52,end)]
def bake():
    world=np.tile(np.eye(4),(F[-1],25,1,1));views=[];lens=[];cloud={}
    for a,(start,end) in enumerate(zip(F,F[1:])):
        ts=np.arange(start,end)/fps
        for i in range(size(a)):
            world[start:end,i]=matrices(a,ts,i)
            for j,(lo,hi) in enumerate(smoke_spans(a,i)):
                t=np.r_[np.arange(lo,hi,1/(180 if a!=14 else 120)),hi]
                points=matrices(a,t,i)@np.array([tail[i%5],0,0,1.])
                cloud[f'{a}_{i}_{j}']=np.c_[t,points[:,:3]]
        for t in ts:
            m,f=camera(a,t);views.append(m);lens.append(f)
    views=np.array(views);lens=np.array(lens)
    for a in range(14):
        sl=slice(F[a],F[a+1])
        cols=size(a)
        mids=np.tile(mid,cols//5)
        center=world[sl,:cols,:3,3]+world[sl,:cols,:3,0]*mids[None,:,None]
        p=np.einsum('tij,tkj->tki',views[sl,:3,:3],center)+views[sl,None,:3,3]
        pad=10.7
        allowed=(.449*(-p[:,:,2]-pad)/np.maximum(abs(p[:,:,0])+pad,aspect*(abs(p[:,:,1])+pad))).min(1)
        target=np.minimum(lens[sl],allowed)
        if 9<=a<=12:target=allowed*.963
        lens[sl]=gaussian_filter1d(target,26,mode='nearest')
    np.save(cache/'planes.npy',world);np.save(cache/'views.npy',views)
    np.save(cache/'lens.npy',lens);np.savez(cache/'trails.npz',**cloud)
    (cache/'acts.txt').write_text(''.join(f'{n+1} {name}\n' for n,name in zip(F,titles)))
    (cache/'holds.json').write_text(json.dumps(holds))
    print(len(views),'frames',len(cloud),'trails',cuts.round(3))
if __name__=='__main__':bake()
