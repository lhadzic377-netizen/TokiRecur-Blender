from pathlib import Path
import numpy as np
import numba as nb
from math import sqrt,exp,sin,cos,floor,pi
P=Path(__file__).parent
rng=np.random.default_rng(9394)
table=rng.uniform(-1,1,(96,96,96)).astype('f')
@nb.njit(inline='always')
def lerp(a,b,t):
    return a+t*(b-a)
@nb.njit
def noise(x,y,z):
    ix=floor(x);iy=floor(y);iz=floor(z)
    u=x-ix;v=y-iy;w=z-iz
    u=u*u*(3-2*u);v=v*v*(3-2*v);w=w*w*(3-2*w)
    a=ix%96;b=iy%96;c=iz%96
    d=(a+1)%96;e=(b+1)%96;f=(c+1)%96
    return lerp(lerp(lerp(table[a,b,c],table[d,b,c],u),lerp(table[a,e,c],table[d,e,c],u),v),lerp(lerp(table[a,b,f],table[d,b,f],u),lerp(table[a,e,f],table[d,e,f],u),v),w)
@nb.njit
def turbulence(x,y,z):
    s=0.;wt=.56
    for i in range(6):
        s+=wt*abs(noise(x,y,z))
        x,y,z=1.626*x+1.235*y,-1.08*x+1.42*y-.99*z,-.59*x+.806*y+1.778*z
        wt*=.568
    return s
@nb.njit
def add(field,origin,step,balls):
    for x,y,z,sx,sy,sz,weight in balls:
        X=(x-origin[0])/step;Y=(y-origin[1])/step;Z=(z-origin[2])/step
        a=sx/step;b=sy/step;c=sz/step
        for i in range(max(0,int(X-1.45*a)),min(field.shape[0],int(X+1.45*a)+1)):
            xx=((i-X)/a)**2
            for j in range(max(0,int(Y-1.45*b)),min(field.shape[1],int(Y+1.45*b)+1)):
                yy=xx+((j-Y)/b)**2
                if yy>2.05:continue
                for k in range(max(0,int(Z-1.45*c)),min(field.shape[2],int(Z+1.45*c)+1)):
                    t=1.97-yy-((k-Z)/c)**2
                    if t>0:field[i,j,k]+=weight*t**4
@nb.njit(parallel=True,fastmath=True)
def generate(field,origin,step,kind):
    a,b,c=field.shape
    result=np.zeros_like(field);heat=np.zeros_like(field)
    factor=1. if kind==0 else .224
    for i in nb.prange(a):
        X=origin[0]+step*i;x=X/factor
        for j in range(b):
            Y=origin[1]+step*j;y=Y/factor
            for k in range(c):
                Z=origin[2]+step*k;z=Z/factor
                if field[i,j,k]<.000002:continue
                u=x*.106;v=y*.106;w=z*.106
                A=noise(u,v,w);B=noise(u+9.44,v-4.31,w);C=noise(u+1.43,v,w-13.)
                tx=u+.311*A;ty=v+.311*B;tz=w+.311*C
                dis=turbulence(tx,ty,tz)
                a0=noise(2.81*tx,2.81*ty,2.81*tz)
                b0=noise(4.83*tx,4.83*ty,4.83*tz)
                c0=noise(11*tx,11*ty,11*tz)
                d=field[i,j,k]**.25-1.19+1.75*(dis-.394)+.339*a0+.147*b0+.063*c0
                if d<=0:continue
                rho=min(1.,d*4.76)*(.12+1.14*dis+.149*a0)
                if kind==0:
                    r=sqrt(X*X+Y*Y)
                    rho*=max(0.,min(1.,(Z-1.75)*1.91))
                    rho*=.68+.32*min(1.,abs(Z-4.)*.18)
                    if r<12 and Z>14:rho*=max(.0,min(1.,(r-6.644)*.29))
                    lum=exp(-sqrt((X*.91)**2+Y**2+((Z-17.)*.91)**2)*.046)
                    lum*=.69+.5*dis+.2*A
                else:
                    lum=.04
                    rho*=.4
                if rho>.005:
                    result[i,j,k]=rho
                    if lum>.006:heat[i,j,k]=lum
    return result,heat
balls=[]
def cloud(x,y,z,a,b,c,complexity=15):
    balls.append((x,y,z,a,b,c,1.0))
    for i in range(complexity):
        theta=rng.uniform(0,2*pi);h=rng.uniform(-.55,.99);f=sqrt(1-h*h)
        k=rng.uniform(.235,.61);rad=rng.uniform(.72,.981)
        pos=np.array([x+a*rad*f*cos(theta),y+b*rad*f*sin(theta),z+c*h*rad])
        balls.append((*pos,a*k,b*k,c*k,1.))
        for j in range(4):
            q=rng.normal(size=3);q=q/np.linalg.norm(q)
            s=k*rng.uniform(.32,.65)
            balls.append((*(pos+q*np.array([a,b,c])*k*.928),a*s,b*s,c*s,.97))
def save(name,origin,step,shape,kind):
    a=np.zeros(shape,'f')
    orig=np.asarray(origin)
    add(a,orig,step,np.array(balls))
    x,y=generate(a,orig,step,kind)
    np.savez(P/(name+'.npz'),density=x,ember=y,step=step,origin=orig)
    print(name,len(balls),x.shape,np.count_nonzero(x),x.max(),flush=True)
nb.set_num_threads(22)
for base in [(-131,22,5,19,13,6),(-111,16,9,18,15,10),(-86,22,13,23,15,13),(-62,13,16,24,18,17),(-39,17,22,23,19,23),(-18,19,20,17,16,23),(5,19,20,21,17,20),(28,15,21,23,17,21),(54,21,23,26,21,25),(80,17,19,23,22,21),(102,17,16,20,16,14),(126,18,10,21,14,13),(149,17,7,14,10,9)]:
    cloud(*base,22)
for base in [(-63,-10,8,21,18,9),(-33,-15,9,15,12,10),(-15,-20,8,15,14,10),(3,-21,12,18,15,14),(19,-15,9,19,13,13),(43,-19,11,18,17,14),(58,-12,14,17,14,14),(76,-9,10,22,14,11),(104,-7,9,19,19,11)]:
    cloud(*base,20)
for s in [-1,1]:
    for j in range(10):
        f=j/9
        cloud(s*(13+f*(63 if s==1 else 39)),6+7*f,12+f*(34 if s==1 else 40),5+f*5,6+5*f,9+f*2,7)
for j in range(46):
    cloud(rng.uniform(-114,129),rng.uniform(-30,-18),4.18,rng.uniform(5,15),6.,rng.uniform(2.1,4.5),6)
for j in range(42):
    x=rng.choice([-1,1])*rng.uniform(27,99)
    cloud(x,rng.uniform(-36,-21),rng.uniform(8,16),rng.uniform(5,11),7.,rng.uniform(4.,10.),9)
save('GroundCloud',[-176.,-61.,0.],.284,(1270,480,272),0)
balls=[]
for s in [-1,1]:
    for j in range(12):
        h=41+j*2.38
        cloud(s*(4.55+.093*(68-h)),0.2+1.57*sin(h*.17),h,1.54+.88*(1-j/12),2.34,3.462,6)
for j in range(12):
    cloud(-5.1-.76*j,1+j*.15,94.-1.29*j,1.6+.098*j,1.46,1.62+.061*j,5)
save('Venting',[-21.,-9.,31.],.148,(265,139,477),1)
