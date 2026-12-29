import numpy as np
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TMP=Path('/tmp/crosswind_astra')
TAU=2*np.pi

def cinders(points):
    # Fine flakes peel away from the heavier particle paths with greater wind drag.
    layers=[points]
    for k in (1,2):
        f,x,y,z,vx,vy,vz,r,a=points.T.copy()
        phase=r*16987+k*7.32
        dx=-.30*k+.61*np.cos(phase)
        dy=.37*np.sin(phase)
        x+=a*dx+.049*np.sin(a*13+phase)
        y+=a*dy
        z+=a*.38*np.sin(phase*2)
        vx+=dx+.28*np.cos(a*13+phase)
        vy+=dy
        vz+=.38*np.sin(phase*2)
        f=(f+3*k)%240
        layers.append(np.stack([f,x,y,z,vx,vy,vz,r*(.63-.09*k),a],1))
    return np.concatenate(layers)

def shape(log,u,a):
    length,r,seed,split=log[:4]
    rng=np.random.default_rng(int(seed))
    alpha,beta,gamma,theta=rng.uniform(0,TAU,4)
    bend=length*(.014 if split else .059)
    taper=.88 if split else rng.uniform(.50,.83)
    x=bend*(np.sin(np.pi*u)*np.cos(alpha)+.24*np.sin(2*TAU*u+beta))
    y=bend*(np.sin(np.pi*u)*np.sin(alpha)+.34*np.sin(1.65*TAU*u+gamma))
    z=(u-.5)*length
    phi=a+theta+.13*np.sin(u*6+beta)
    factor=1+.052*np.cos(phi*3+u*3)+.044*np.cos(phi*5+u*8)+.05*np.sin(12*u+alpha)
    if split:
        factor=np.minimum(factor,np.minimum(.52/np.maximum(.1,np.cos(phi)),.71/np.maximum(.1,np.sin(phi+.25))))
    else:
        factor+=.16*np.cos(phi*2+u*5)*np.sin(9*u+alpha)+.08*np.sin(21*u+beta)
    radius=r*factor*(1-u*(1-taper))
    return np.stack(np.broadcast_arrays(x+radius*np.cos(a),y+radius*np.sin(a),z),axis=-1)

def surface(log,n,m):
    return shape(log,np.linspace(0,1,n)[:,None],TAU*np.arange(m)[None,:]/m)

def sides(n,m):
    a=np.arange((n-1)*m).reshape(-1,m)
    b=np.roll(a,-1,axis=1)
    return np.stack((a,b,b+m,a+m),-1).reshape(-1,4)
