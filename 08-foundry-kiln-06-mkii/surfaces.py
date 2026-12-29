import random,cv2,numpy as np
from pathlib import Path
from PIL import Image
P=Path(__file__).parent
N=4096
cv2.setNumThreads(6)
rng=np.random.default_rng(927)
r=random.Random(223)
def layer(x,y=None):
    a=rng.standard_normal((y or x,x),dtype='f')
    return cv2.resize(a,(N,N),interpolation=cv2.INTER_CUBIC)
def clip(x):return np.clip(x,0,1)
def save(n,a,b,c):
    Image.fromarray((clip(np.stack([a,b,c],axis=2))*255).astype('uint8')).save(P/(n+'.png'),compress_level=1)
def soften(v,s):
    return cv2.GaussianBlur(v,(0,0),s)
grain=layer(N)
pitting=layer(1468)
broad=layer(7)*.5+layer(19)*.32+layer(73)*.19+layer(146)*.12+layer(438)*.096+grain*.036
smear=layer(770,11)*.19+layer(87,8)*.21+layer(2218,96)*.116+layer(236,73)*.11
damage=np.zeros((N,N),np.uint8)
rust=np.zeros_like(damage)
for j in range(417):
    cx=r.randrange(N);cy=r.randrange(N);a=r.uniform(-3.14,3.14)
    for k in range(r.randrange(1,9)):
        x=cx+r.gauss(0,19);y=cy+r.gauss(0,21)
        ang=a+r.gauss(0,.047)
        d=r.uniform(14,221)
        for l in range(7):
            X=x+np.cos(ang)*d/7;Y=y+np.sin(ang)*d/7
            if r.random()<.891:
                cv2.line(damage,(int(x),int(y)),(int(X),int(Y)),r.randint(39,239),r.choice([1,1,2,3]),cv2.LINE_AA)
            ang+=r.gauss(0,.031)
            x=X;y=Y
for j in range(740):
    cx=r.randrange(N);cy=r.randrange(N)
    scale=r.uniform(.1,1.)**2
    for k in range(int(45*scale)+3):
        x=int(r.gauss(cx,63*scale));y=int(r.gauss(cy,24*scale))
        rad=r.randint(1,3)+int(scale*r.expovariate(.13))
        cv2.ellipse(rust,(x,y),(rad,int(rad*.44)+1),r.randrange(180),0,360,r.randrange(84,256),-1)
scar=damage.astype('f')/255
rust=rust.astype('f')/255
oxide=clip(rust+soften(rust,4)*.54+.139*pitting+.212*layer(409)+.14*grain-.402)
s=clip(scar+oxide*1.78+clip(layer(494)*.29+pitting*.18+broad*.3-.82))
patina=clip(.484+.23*broad+.162*smear+.026*grain-.187*soften(oxide,7.5))
rough=clip(.47+.068*broad+.207*smear+.05*pitting+.031*grain+.18*soften(scar,4))
save('Enamel',patina,rough,s)
save('Relief',.59+.051*pitting+.029*grain+.028*layer(441)-.421*s,.53+.183*layer(57)+.186*layer(412)+.111*pitting+.08*grain,.5+.089*layer(38)+.061*smear+.052*grain-.236*soften(s,5))
galv=layer(44)*.172+layer(24,369)*.074+layer(73,2813)*.126+grain*.053
save('Metal',.49+galv+.033*pitting,.49+.127*layer(63)+.217*smear+grain*.036+.149*s,.54-.4*s+.095*galv+.087*grain)
wet=layer(8)*.35+layer(17)*.142+layer(34)*.085+layer(106)*.041+layer(768)*.014
aggregate=layer(428)*.116+layer(1167)*.111+grain*.093+layer(168)*.064
macro=layer(9)*.079+layer(22)*.069+layer(65)*.037
cracks=np.zeros((N,N),np.uint8)
for _ in range(127):
    x=r.randrange(N);y=r.randrange(N);theta=r.uniform(0,6.28)
    for i in range(r.randint(19,103)):
        ang=theta+r.gauss(0,.483)
        newx=int(x+np.cos(ang)*r.uniform(2,21));newy=int(y+np.sin(ang)*r.uniform(2,21))
        cv2.line(cracks,(x,y),(newx,newy),r.randint(85,242),r.randint(1,4),cv2.LINE_AA)
        x=newx;y=newy;theta+=r.gauss(0,.128)
cracks=cracks.astype('f')/255
save('Rain',.439+aggregate*.706+macro-.47*cracks,.47+.54*wet,.524+aggregate*.631+macro*.18-.47*cracks)
