from pathlib import Path
import numpy as np
import cv2
from scipy.spatial import cKDTree
cv2.setNumThreads(6)
D=Path(__file__).resolve().parents[1]/'maps'
rng=np.random.default_rng(4432)
R=rng.uniform
H,W=2800,1152
y,x=np.mgrid[0:H,0:W].astype('f')
def field(h,w=None):
    v=rng.standard_normal((h,w or max(2,round(h*W/H))),dtype=np.float32)
    return cv2.resize(v,(W,H),interpolation=cv2.INTER_CUBIC)
def blur(m,d):
    return cv2.GaussianBlur(m,(0,0),d)
def save(name,v):
    cv2.imwrite(str(D/(name+'.png')),np.uint8(np.clip(v[::-1],0,255)))
u=x/(W-1)*2-1
t=y/(H-1)
veins=np.zeros((H,W),np.uint8)
def stroke(points,weight,brightness):
    pts=np.int32([[(a+1)*.5*(W-1),b*(H-1)/400] for a,b in points])
    cv2.polylines(veins,[pts],False,brightness,weight,cv2.LINE_AA)
for side in [-1,1]:
    for k in range(16):
        start=10+25*k+R(-5,5)+(9 if side>0 else 0)
        run=min(start*.8+6, R(53,79))
        def strand(q):
            return start+run*(.61*q+.39*q*q)+1.6*np.sin(6*q+k)*q
        for j in range(1,11):
            q=j/12+R(-.015,.015)
            for sign in [1,-1]:
                extent=R(.06,.29)
                pts=[]
                for h in np.linspace(0,1,15):
                    a=q+extent*h
                    s=strand(q)+h*(R(14,15) if sign==1 else -3)+h*extent*run*.4
                    pts.append((a*side,s+np.sin(7*h+j)*.55+R(-.13,.13)))
                stroke(pts,1 if j>6 else 2, int(R(76,152)))
        for j in range(7):
            pts=[(q*side,strand(q)) for q in np.linspace(j/7,(j+1)/7,19)]
            stroke(pts,max(1,5-int(j*.65)),int(226-11*j))
warpX=x+field(60)*2.4+field(243)*.67
warpY=y+field(106)*2.7+field(342)*.68
v=cv2.remap(veins,warpX,warpY,cv2.INTER_LINEAR).astype('f')/255
v=.55*v+.34*blur(v,2.1)+.32*blur(v,6)
def cells(n,drift):
    sites=rng.random((n,2))*[W,H]
    tree=cKDTree(sites)
    p=np.stack([x+field(93)*drift,y+field(119)*drift],axis=-1)
    dist,id=tree.query(p,k=2,workers=6)
    gap=(dist[:,:,1]-dist[:,:,0]).astype('f')
    return np.exp(-gap*gap*.54),rng.normal(size=n).astype('f')[id[:,:,0]]
net,patch=cells(4600,7)
pores,tissue=cells(74500,1.9)
grain=field(H)
mottle=field(17)*.038+field(39)*.032+field(120)*.028+field(325)*.043
fleck=np.maximum(0,field(640)-1.6)
bright=mottle+.04*tissue+.042*patch+.034*grain-.29*fleck+.08*net+.059*pores+.34*v
edge=np.exp(-np.square((abs(u)-1)*53))
value=.73+bright+edge*.13
vein=np.maximum(v,.50*edge)
color=np.stack([113*value+46*vein,177*value+40*vein,25*value+23*vein],axis=2)
save('chlorophyll',color[:,:,::-1])
save('cuticle',109+76*v+29*net+27*pores+15*grain+7*patch+15*mottle+6*tissue)
save('ribs',v*215)
save('wax',119-35*v+18*patch+13*tissue+19*grain+19*field(55))

# A distant canopy beyond the focus plane doubles as the transmitted environment.
H,W=1440,2560
y,x=np.mgrid[0:H,0:W].astype('f')
x=x/W
y=y/H
sky=np.zeros((H,W,3),np.float32)+[4.,10.,12.]
def pool(px,py,w,h,rgb):
    sky[:]+=np.exp(-((x-px)/w)**2-((y-py)/h)**2)[:,:,None]*np.float32(rgb)
pool(.23,.72,.28,.32,(9,23,36))
pool(.29,.99,.19,.22,(20,67,48))
pool(.54,.96,.17,.33,(39,76,9))
pool(.59,.34,.14,.19,(24,46,4))
pool(.81,.69,.22,.36,(20,38,4))
pool(.1,.2,.13,.18,(1,8,14))
pool(.97,.19,.18,.34,(8,22,24))
pool(.61,1.07,.16,.17,(76,104,8))
sky*=np.clip(1+field(7,14)*.12+field(20)*.064,.52,1.5)[:,:,None]
shapes=np.zeros_like(sky)
for i in range(146):
    a,b=R(0,1),R(0,1)
    if .31<a<.66 and b<.74: continue
    k=R(.05,.46)*(.08+.95*b**1.8)
    c=np.array([66,124,20] if a>.4 else [36,116,103])*k
    cv2.circle(shapes,(int(W*a),int(H*b)),int(R(20,147)),tuple(c),-1,cv2.LINE_AA)
sky+=blur(shapes.astype('f'),10)
save('canopy',sky[:,:,::-1])
