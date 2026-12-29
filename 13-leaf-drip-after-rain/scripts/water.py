from math import pi,sin,cos,exp,sqrt
import numpy as np
import bpy

def ease(t):
    t=min(1,max(0,t))
    return t*t*(3-2*t)

def flex(t):
    a=t-148
    load=ease(t/148)
    if a<=0:
        return -8*load
    return -8*(1-ease(a/10))+2.7*exp(-a/17)*sin(.39*(a-9))*ease(a/11)*(1-ease((a-60)/25))

def drops(t):
    a=t-148
    head=7+flex(t)
    e=ease((t-80)/68)
    growth=ease(t/132)
    water=(4.3**3+(28.5**3-4.3**3)*growth)**(1/3)
    extension=ease((t-115)/33)
    joint=-1.1+16.2*extension
    throat=(.76+.7*growth)*(1-ease((t-140)/8))
    stretch=1.015+.38*e+1.05*extension
    lift=.82*extension
    travel=0
    if a>0:
        # Free fall follows a quadratic trajectory; the pointed crown recoils first.
        travel=1.32*a+.083*a*a
        stretch=1+1.445*(1-ease(a/23))+.206*sin(.47*(a-21))*exp(-max(a-21,0)/14)*ease((a-14)/8)
        lift=.82*(1-ease(a/23))
    def size(st,l):
        # The solid of revolution has equal volume across deformation phases.
        return 28.5/((1+st*(1-.4*l+(3/35)*l*l))/2)**(1/3)
    r=size(stretch,lift)*water/28.5
    centre=joint+stretch*r
    if a>=0:
        centre=15.1+2.445*size(2.445,.82)+travel+flex(t)-flex(148)
    def main(u):
        up=np.maximum(-u,0)
        x=1.5*e+.024*travel
        z=head-centre-r*u*np.where(u<0,stretch,1)
        radius=r*np.sqrt(np.maximum(0,1-u*u))*(1-lift*up*up)
        radius=np.sqrt(radius**2+(throat*up**9)**2)
        return x+1.35*(1-up)*e*(1-ease(a/18)),z,radius
    def remnant(u):
        length=3.2+14.6*extension
        if a>0: length=4.85+12.95*(1-ease(a/7))+1.55*sin(a*.69)*exp(-a/9)*ease(a/6)+4.38*ease((a-49)/43)
        w=(1+u)/2
        z=head+1.68-length*w
        rr=2.45+1.86*ease((a-49)/43) if a>0 else 2.45
        neck=.47*extension*(1-ease(a/7))
        radius=rr*np.sqrt(np.maximum(0,1-u*u))*(1-neck*np.sin(pi*w))
        return 1.48*w*extension*(1-ease(a/15)),z,radius
    def satellite(u,j):
        k=max(0,a-2*j)
        rr=[2.67,1.14][j]*ease((k+.2)/3.5)
        z0=[15.4,10.9][j]+[1.46,.765][j]*k+.080*k*k
        y=7+flex(148)-z0
        osc=1+.58*exp(-k/8)*cos(k*.57)
        return 1.52+[.062,-.054][j]*k,y-u*rr*osc,max(.0001,rr)/sqrt(osc)*np.sqrt(np.maximum(0,1-u*u))
    return [main,remnant,lambda u:satellite(u,0),lambda u:satellite(u,1)]

def animate(stage,mat,leaf):
    for t in range(241):
        leaf.location.z=flex(t)
        leaf.location.x=.22*flex(t)
        leaf.keyframe_insert(data_path='location',frame=t+1)
    for j,label in enumerate(['01  •  Pendant','02  •  Meniscus','03  •  Satellite','04  •  Mist bead']):
        rows,cols=[(72,64),(36,32),(24,24),(18,18)][j]
        u=-np.cos(np.linspace(0,pi,rows))[:,None]
        angles=np.arange(cols)*2*pi/cols
        faces=[(i*cols+k,i*cols+(k+1)%cols,(i+1)*cols+(k+1)%cols,(i+1)*cols+k) for i in range(rows-1) for k in range(cols)]
        faces.extend([tuple(range(cols)),tuple(range((rows-1)*cols,rows*cols))])
        def coords(t):
            x,z,r=drops(t)[j](u)
            r=np.maximum(.00008,r)
            p=np.empty((rows,cols,3),'f')
            p[:,:,0]=x+r*np.cos(angles)+(.22*flex(min(t,148)) if j!=1 else .22*flex(t))
            p[:,:,1]=r*np.sin(angles)-.12
            p[:,:,2]=z
            return p.reshape(-1,3)
        me=bpy.data.meshes.new(label)
        me.from_pydata(coords(0).tolist(),[],[tuple(reversed(f)) if len(f)==4 else (tuple(reversed(f)) if f[0] else f) for f in faces])
        me.shade_smooth()
        me.materials.append(mat)
        ob=bpy.data.objects.new(label,me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent=stage
        ob.visible_shadow=False
        ob.shape_key_add(name='Rest')
        keys=me.shape_keys
        keys.use_relative=False
        for t in range(1,241):
            key=ob.shape_key_add(name=f'{t+1:03d}',from_mix=False)
            key.interpolation='KEY_LINEAR'
            key.data.foreach_set('co',coords(t).ravel())
        keys.driver_add('eval_time').driver.expression='10*(frame-1)'
