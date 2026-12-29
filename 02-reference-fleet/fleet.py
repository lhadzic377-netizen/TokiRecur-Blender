from pathlib import Path
import bpy, bmesh
import numpy as np
from math import pi, sin, cos, sqrt, exp, radians
from mathutils import Vector, Quaternion

folder=Path(__file__).parent
target=folder/'ReferenceFleet.blend'
assert bpy.app.background and not target.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Reference Fleet | Static models'
scene.unit_settings.system='NONE'
scene.world=bpy.data.worlds.new('Neutral')
scene.world.color=(.18,.18,.18)

def finish(name,c,rough=.45,m=.27,paint=False):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*c,1)
    mat.use_nodes=True
    nt=mat.node_tree
    shader=nt.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*c,1)
    shader.inputs['Metallic'].default_value=m
    shader.inputs['Roughness'].default_value=rough
    if paint:
        noise=nt.nodes.new('ShaderNodeTexNoise');noise.location=(-870,220)
        noise.inputs['Scale'].default_value=61
        noise.inputs['Detail'].default_value=5
        grain=nt.nodes.new('ShaderNodeValToRGB');grain.location=(-595,223)
        for i,scale in enumerate([.868,1.11]):
            grain.color_ramp.elements[i].color=(*(k*scale for k in c),1)
        nt.links.new(noise.outputs['Fac'],grain.inputs[0])
        nt.links.new(grain.outputs[0],shader.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump');bump.location=(-338,-161)
        bump.inputs['Strength'].default_value=.136
        bump.inputs['Distance'].default_value=.0027
        nt.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],shader.inputs['Normal'])
    if rough<.2:
        shader.inputs['Coat Weight'].default_value=.52
        shader.inputs['Coat Roughness'].default_value=.058
    return mat
void=finish('Shadow',(.006,.009,.014),.66,.08)
seal=finish('Elastomer',(.019,.024,.033),.49,.12)
smoke=finish('Smoke bronze',(.076,.048,.042),.091,.68)
glass=finish('Petroleum glass',(.019,.052,.087),.076,.73)
gold=finish('Champagne glass',(.184,.115,.05),.107,.714)
titanium=finish('Brushed titanium',(.205,.196,.189),.345,.76)
burnt=finish('Oxide',(.085,.075,.074),.438,.663)
bright=finish('Bright trim',(.477,.501,.501),.32,.63)
ink=finish('Fine graphite seams',(.047,.057,.073),.52,.16)
red=finish('Ruby',(.535,.013,.009),.19,.37)
green=finish('Jade',(.011,.387,.243),.19,.37)
cream=finish('Warm grey stencil',(.472,.49,.479),.476,.184)
def airframe(index,label,location,base,contrast,trim):
    global collection,parent,palette,skin,patch,border,prefix
    prefix='%02d'%index
    collection=bpy.data.collections.new(prefix+'  |  '+label)
    scene.collection.children.link(collection)
    parent=bpy.data.objects.new(collection.name+'  |  move',None)
    collection.objects.link(parent);parent.location=location
    parent.empty_display_size=.55
    parent['Reference order']=index
    parent['Asset type']='Static exterior study'
    skin,patch,border=[finish(prefix+'  |  '+key,c,paint=True) for key,c in zip(['Finish','Contrast','Edge'],[base,contrast,trim])]
    palette=[skin,patch,border,ink,seal,titanium,void,cream]
def link(name,data):
    o=bpy.data.objects.new(prefix+'  '+name,data)
    collection.objects.link(o);o.parent=parent
    return o
def mesh(name,v,f,m,index=None,smooth=True):
    v=np.asarray(v,'f').reshape(-1,3)
    assert np.isfinite(v).all(),name
    data=bpy.data.meshes.new(prefix+'  '+name)
    data.from_pydata(v.tolist(),[],f)
    mats=m if isinstance(m,list) else [m]
    for item in mats:data.materials.append(item)
    if index is not None:data.polygons.foreach_set('material_index',np.asarray(index,'i').ravel())
    if smooth:data.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    data.update()
    if data.validate():raise RuntimeError(name)
    return link(name,data)
def solid(name,rows,m,ids=None,smooth=True):
    xyz=np.asarray(rows,float)
    n,k=xyz.shape[:2]
    q=np.arange((n-1)*k)
    nxt=q+1-(q%k==k-1)*k
    faces=np.stack([q,q+k,nxt+k,nxt],1).tolist()
    faces.extend([list(range(k)),list(range(n*k-1,(n-1)*k-1,-1))])
    idx=None if ids is None else np.r_[np.asarray(ids).ravel(),0,0]
    o=mesh(name,xyz,faces,m,idx,smooth)
    me=o.data
    me.polygons[-1].use_smooth=me.polygons[-2].use_smooth=False
    if o.data.polygons[0].normal.length<.001:raise ValueError(name)
    # Unwrap the circular perimeter without a discontinuity across a face.
    uv=me.uv_layers.new(name='Skin')
    u=np.tile(np.arange(k)/k,n-1);v=np.repeat(np.arange(n-1)/(n-1),k)
    coords=np.stack([np.stack([u,v],1),np.stack([u,v+1/(n-1)],1),np.stack([u+1/k,v+1/(n-1)],1),np.stack([u+1/k,v],1)],axis=1).reshape(-1,2)
    a=np.arange(k)*2*pi/k
    cap=.5+.485*np.stack([np.sin(a),np.cos(a)],1)
    uv.data.foreach_set('uv',np.vstack([coords,cap,cap[::-1]]).astype('f').ravel())
    return o
def pipe(name,points,r,m=ink,loop=False):
    a=np.asarray(points,float)
    c=bpy.data.curves.new(prefix+'  '+name,'CURVE')
    c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=2;c.use_fill_caps=True
    sp=c.splines.new('POLY');sp.points.add(len(a)-1)
    sp.points.foreach_set('co',np.c_[a,np.ones(len(a))].astype('f').ravel())
    sp.use_cyclic_u=loop;c.materials.append(m)
    return link(name,c)
def seq(a,b,n):return np.linspace(a,b,n)
def interp(x,table):
    table=np.asarray(table,float)
    t=table[:,0];v=table[:,1:]
    slope=np.diff(v,axis=0)/np.diff(t)[:,None]
    l,r=slope[:-1],slope[1:]
    mids=np.divide(2*l*r,l+r,where=(l*r>0),out=np.zeros_like(l))
    g=np.vstack([slope[:1],mids,slope[-1:]])
    i=np.clip(np.searchsorted(t,x)-1,0,len(t)-2)
    h=(t[i+1]-t[i])[:,None];a=np.clip((x-t[i])[:,None]/h,0,1)
    return v[i]+(v[i+1]-v[i])*a*a*(3-2*a)+a*(1-a)*h*((1-a)*g[i]-a*g[i+1])
def signpow(t,n):return np.sign(t)*abs(t)**n
def section(x,profile,k):
    y,z,w,h,e=interp(x,profile).T[:,:,None]
    a=np.arange(k)*2*pi/k
    yy=y+w*signpow(np.sin(a),e)
    zz=z+h*signpow(np.cos(a),np.minimum(e,1.13))
    return np.stack([np.broadcast_to(x[:,None],yy.shape),yy,zz],axis=2)
def shell(name,profile,m=None,n=181,k=104,style=None,smooth=True):
    x=np.unique(np.r_[seq(profile[0][0],profile[-1][0],n),np.asarray(profile)[:,0]])
    x=x[np.r_[True,np.diff(x)>1e-5]]
    rows=section(x,profile,k)
    ids=None
    if style:
        u=rows[:-1,:,0];v=rows[:-1,:,1];w=rows[:-1,:,2]
        ids=style(u,v,w)
    solid(name,rows,palette if style else (skin if m is None else m),ids,smooth)
    return rows
def seam(rows,x,r=.008,m=ink):
    pipe('Transverse joint',rows[np.argmin(abs(rows[:,0,0]-x))],r,m,True)
def bead(name,p,scale,m):
    x,y,z=p;w,d,h=scale
    u=seq(-1.531,1.531,19)[:,None];v=np.arange(32)*2*pi/32
    rows=np.stack([x+w*np.sin(u)+0*v,y+d*np.cos(u)*np.sin(v),z+h*np.cos(u)*np.cos(v)],2)
    solid(name,rows,m)
def foil(name,side,stations,thickness,fin=False,painted=False):
    # Retain the exact break lines of the planform even where the trailing edge reverses sweep.
    a=np.array(stations,float)
    dist=np.concatenate([np.linspace(lo,hi,max(8,int(194*(hi-lo)/(a[-1,0]-a[0,0]))),endpoint=False) for lo,hi in zip(a[:-1,0],a[1:,0])]+[a[-1:,0]])
    z0,front,back,h=np.array([np.interp(dist,a[:,0],a[:,j]) for j in [3,1,2,4]])[:,:,None]
    phi=np.arange(224)*2*pi/224
    t=.5-.5*np.cos(phi)
    x=front+(back-front)*t
    delta=h*thickness*np.sin(phi)*(1.19-.55*t)
    base=z0+.019*np.sin(pi*t)-.024*t
    if fin:
        y=side*(base+delta);z=np.broadcast_to(dist[:,None],x.shape)
    else:
        y=side*np.broadcast_to(dist[:,None],x.shape);z=base+delta
    rows=np.stack((x,y,z),axis=2)
    a0=t[None,:]+0*x
    v=(dist[:,None]-dist[0])/(dist[-1]-dist[0])
    ids=np.zeros(x.shape,'i')
    if painted:
        patchmap=np.sin(x*1.46+y*1.17)+.47*np.sin(y*3.12-x*1.21)+.34*np.cos(x*3.2+.42*y)
        ids[(patchmap>.029)&(a0>.095)&(a0<.843)]=1
    ids[(a0<.037)|(a0>.932)|(v>.963)]=2
    ids[(a0>.727)&(a0<.922)&(v<.92)]=1
    if fin:ids[v[:,0]>.87]=2
    solid(name,rows,palette,ids[:-1])
    for top in (1,-1):
        for k in [24,73,91]:
            if k==24 and fin:continue
            line=rows[:,k*top]
            pipe('Boundary tape' if k==24 else 'Inset joint',line,.008 if k!=73 else .012,border if k==24 else ink)
        for val in [.245,.621,.883]:
            i=int(val*(len(dist)-1))
            pipe('Panel break',rows[i,np.arange(73,111)*top],.007)
    return rows
def canopy(table,tint,arches=(),faceted=False):
    rows=shell('Smoked glazing',table,tint,111 if not faceted else 27,96 if not faceted else 12,smooth=not faceted)
    k=rows.shape[1]
    for side in [-1,1]:
        pipe('Canopy shoulder',rows[:,side*(k//4)],.037,border)
        pipe('Canopy seal',rows[:,side*(k//4)]+[0,0,.035],.017,seal)
    for x in arches:
        i=np.argmin(abs(rows[:,0,0]-x))
        profile=rows[i,np.arange(-k//4,k//4+1)]
        pipe('Glazing mullion',profile,.029,seal)
        pipe('Glazing surround',profile+[.024,0,.009],.017,border)
    return rows
def panel(name,p0,U,V,w,h,mat,bevel=.01):
    origin=np.array(p0);u=Vector(U).normalized();v=Vector(V).normalized()
    n=np.array(u.cross(v).normalized());u=np.array(u)*w;v=np.array(v)*h
    shape=np.array([[-.39,-.5],[.39,-.5],[.5,-.39],[.5,.39],[.39,.5],[-.39,.5],[-.5,.39],[-.5,-.39]])
    row=origin+shape[:,0:1]*u+shape[:,1:2]*v
    rows=np.stack((row-.018*n,row+.007*n,row+(origin-row)*bevel+.014*n))
    solid(name,rows,mat,smooth=False)
def collar(y,z,end,r):
    def circle(x,rad):
        a=np.arange(96)*2*pi/96
        return np.stack([np.zeros_like(a)+x,y+rad*np.sin(a),z+rad*np.cos(a)],1)
    vals=[(-1.31,1.02),(-1.14,1.027),(-1.1,1.045),(-.91,1.032),(-.855,1.),(-.617,1.018),(-.552,1.01),(-.03,.84),(0,.826),(-.01,.761),(-.344,.715),(-.46,.66)]
    rows=np.array([circle(end+x*r,r*q) for x,q in vals])
    ids=np.zeros((len(vals)-1,96),'i')
    ids[1:3]=1;ids[3]=2;ids[5]=1;ids[6,::4]=2;ids[6,1::4]=3;ids[7:9]=1;ids[9:]=2
    solid('Fluted rear rim',rows,[burnt,titanium,void,ink],ids)
    for i in range(0,96,4):pipe('Flute',rows[6:9,i],.007,titanium)
    pipe('Rolled edge',rows[8],.012,bright,True)
    for j in [2,4,5]:pipe('Joint',rows[j],.009,seal,True)
def painted(x,y,z):
    wave=np.sin(x*1.56+y*2.44)+.36*np.cos(4.13*y-1.34*x)+.44*np.sin(2.72*x)
    return np.where(x<2.51,2,np.where((wave>.34)&(z>-.1),1,0))
def inlet(rows):
    a=rows[0]
    c=a.mean(axis=0)
    ring=np.array([(a-c)*s+c+[d,0,0] for s,d in [(1.01,.034),(.998,-.027),(.949,-.042),(.903,-.033),(.879,.013)]])
    ids=np.tile([0,0,1,2],(len(a),1)).T
    solid('Rolled lip',ring,[border,seal,void],ids)
    face=np.array([(a-c)*s+c+[d,0,0] for s,d in [(.914,-.029),(.899,.028)]])
    solid('Dark inset',face,void,smooth=False)

def flying(first):
    if first:
        airframe(1,'Obsidian',(-21.,-2.,0.),(.051,.068,.089),(.035,.048,.064),(.093,.116,.141))
        stations=[(0,0,20.84,0,1.41),(1.62,1.32,19.64,.015,1.31),(4.77,3.81,16.84,.021,.986),(7.68,6.13,19.18,-.01,.717),(10.66,8.52,16.45,-.014,.491),(13.36,10.65,18.61,.01,.404),(17.35,13.87,15.39,.014,.235),(20.85,16.63,18.24,.014,.175),(25.84,20.51,22.18,-.031,.124),(26.12,20.74,21.78,-.054,.069)]
        # Outer panels are swept strips; only the inboard edge has the deep sawtooth.
        stations[6:]=[(16.53,13.18,16.02,0,.27),(25.79,20.46,23.22,-.068,.097),(26.12,20.734,22.87,-.082,.067)]
    else:
        airframe(2,'Cirrus',(5.,-11.,0.),(.228,.28,.354),(.181,.226,.292),(.288,.352,.429))
        stations=[(0,0,15.15,0,1.31),(2.79,2.123,14.31,0,1.113),(4.89,4.896,14.62,.013,.834),(6.23,6.019,13.977,.014,.475),(7.52,6.71,14.019,.013,.344),(14.51,10.278,13.612,-.076,.156),(17.31,11.756,13.066,-.126,.09),(18.27,12.287,12.812,-.121,.047)]
    length=stations[0][2];span=stations[-1][0]
    # A single closed shell avoids a center seam and carries both wing halves into the raised crown.
    knots=np.array(stations,float)
    ys=np.unique(np.r_[seq(-span,span,629),-knots[:,0],knots[:,0]])
    ys=ys[np.r_[True,np.diff(ys)>1.e-5]]
    def surface(y,t,sg=1):
        a=np.abs(y)
        v=np.interp(a,knots[:,0],knots[:,1]);w=np.interp(a,knots[:,0],knots[:,2])
        x=v+(w-v)*t
        z=np.interp(a,knots[:,0],knots[:,3])
        h=np.interp(a,knots[:,0],knots[:,4])
        p=2*np.sqrt(np.maximum(0,t*(1-t)))*(1.336-.825*t)
        rise=.298*np.exp(-((x-4.78)/3.39)**2-(a/2.614)**2)
        shoulder=.626*np.exp(-((x-10.02)/4.03)**2-((a-4.61)/1.62)**2) if first else .172*np.exp(-((x-9.22)/2.95)**2-((a-3.316)/1.5)**2)
        z=z+p*((h+rise+shoulder) if sg>0 else -h*.659)
        return np.stack(np.broadcast_arrays(x,y,z),-1)
    a=np.arange(320)*2*pi/320;t=(1-np.cos(a))*.5
    rows=surface(ys[:,None],t)
    rows[:,161:]=surface(ys[:,None],t[161:],-1)
    ids=np.zeros(rows.shape[:2],'i')
    ids[:,(t<.019)|(t>.961)]=2
    ids[:,(t>.757)&(t<.935)]=1
    ids[abs(ys)<(7.1 if first else 4.44),:]=0
    ids[abs(ys)>span*.938,:]=1
    solid('Continuous folded wing',rows,palette,ids[:-1])
    def top(x,y):
        v=np.interp(abs(y),knots[:,0],knots[:,1]);w=np.interp(abs(y),knots[:,0],knots[:,2])
        return surface(y,np.clip((x-v)/(w-v),0,1))
    for side in [-1,1]:
        for t in [.031,.056,.222,.755,.937]:
            y=seq(2.53 if t<.067 else span*.325,span-.105,210)*side
            pipe('Conformal wing seam',surface(y,t),.011 if t<.7 else .014,border if t==.056 else ink)
        for d in ([7.71,10.63,13.36,16.48,19.6,23.87,25.38] if first else [5.86,7.49,11.04,14.1,16.93]):
            pipe('Panel split',surface(d*side,seq(.021,.986,78)),.009,seal if first else ink)
        for d,xx in ([(2.14,5.82),(3.16,8.33),(7.02,10.67),(1.74,12.16),(2.76,14.26)] if first else [(1.33,7.),(2.87,8.36),(3.31,11.71),(.73,9.51),(6.17,10.72)]):
            y=side*d
            raw=[(-.54,-.28),(-.414,-.383),(.45,-.383),(.56,-.26),(.56,.27),(.41,.382),(-.45,.382),(-.54,.26),(-.54,-.28)]
            path=[]
            for h,k in zip(raw,raw[1:]):
                path.extend(top(xx+seq(h[0],k[0],9),y+seq(h[1],k[1],9)))
            pipe('Access outline',path,.012,border)
        edge=top(stations[-2][1]+.7,side*(span-.34))
        bead('Marker',edge,(.13,.081,.032),red if side<0 else green)
        if first:
            y=side*4.679
            center=top(9.183,y)[2]
            fairing=shell('Upper shoulder',[(7.821,y,center-.11,.159,.076,.8),(8.84,y,center-.146,1.134,.329,.692),(10.22,y,center-.272,1.392,.695,.68),(13.645,y,center-.512,1.12,.543,.753),(15.37,y,.634,.93,.266,.73),(16.164,y,.297,.613,.093,.741)],patch,95)
            shell('Dorsal shadow',[(8.91,y,center+.111,.846,.128,.621),(9.455,y,center+.139,.945,.238,.631),(10.49,y,center+.304,.629,.151,.67),(11.31,y,center+.298,.23,.055,.61)],void,65)
            pipe('Fairing edge',fairing[16:74,23],.015,border)
            for j in range(4):pipe('Trailing slat',top(seq(14.29,15.726,28),y+side*(.34-.186*j)),.019,seal)
        else:
            y=3.31*side
            strip=top(seq(13.28,14.03,31)[:,None],seq(y-.998,y+.998,39)[None,:])
            for j in range(0,30,2):pipe('Dark trailing grille',strip[j],.034,void)
            for j in range(3):
                p=top(11.72+.4*j,side*(9.89+.15*j));bead('Satin insert',p,(.116,.31,.027),patch)
    if first:
        flight_deck([(2.02,0,.972,.081,.067,.911),(2.94,0,1.391,.821,.323,.778),(4.185,0,1.583,1.196,.682,.701),(6.084,0,1.626,1.382,.59,.79),(8.196,0,1.726,1.099,.285,.91),(10.842,0,1.44,.371,.109,.913)],first)
    else:
        flight_deck([(1.566,0,.929,.081,.078,.81),(2.813,0,1.349,.844,.424,.779),(4.519,0,1.553,1.138,.668,.829),(5.756,0,1.564,.899,.476,.897),(7.054,0,1.594,.18,.111,.875)],first)

def flight_deck(profile,first):
    x=np.sort(np.unique(np.r_[seq(profile[0][0],profile[-1][0],117),np.array(profile)[:,0]]))
    x=x[np.r_[True,np.diff(x)>1e-5]]
    a=section(x,profile,128)
    ids=np.zeros(a.shape[:2],'i')
    c=abs(np.arange(128)+.5-64);q=64-c
    f=x[:,None]
    lo=2.735 if first else 2.153
    hi=4.575 if first else 4.973
    mask=(f>lo+.016*q)&(f<hi+.019*q)&(q<27)&(q>1.)
    ids[mask]=1
    ids[mask&(q>15)&(q<17)]=2
    solid('Raised cabin and inset panes',a,[skin,glass if first else smoke,border],ids[:-1])
    for side in (-1,1):
        edge=a[(x>lo+.41)&(x<hi+.514),side*27]
        pipe('Window rim',edge,.029,border)
        for i in (1,16):
            p=a[(x>lo+.016*i)&(x<hi+.019*i),side*i]
            pipe('Cabin post',p,.023,border)
        for j in (lo,hi):
            p=np.array([a[np.argmin(abs(x-j-(.016 if j==lo else .019)*i)),side*i] for i in range(1,28)])
            pipe('Glazing perimeter',p,.022,border)
flying(True)
flying(False)

def detail(rows,positions):
    for x in positions:seam(rows,x,.006)
    for side in [-1,1]:
        start=len(rows)//5
        for j,mat in [(18,border),(32,ink)]:
            pipe('Longitudinal joint',rows[start:-8,side*j],.006,mat)
        for p in [.319,.368,.572,.678,.795]:
            i=round(p*len(rows))
            for j in (9,14,19,23):
                bead('Flush pin',rows[i,j*side],(.015,.013,.012),titanium)

def dome(table,tint,hoops):
    v=canopy(table,tint,hoops)
    for j in [20,76]:
        pipe('Glazing trim',v[9:-11,j],.009,seal)
    for side in [-1,1]:
        for k in range(13,len(v)-13,9):
            bead('Fastener',v[k,side*24],(.013,.012,.011),bright)
def lip_detail(a,side):
    inlet(a)
    for j in [26,35]:
        pipe('Lower seam',a[:68,side*j],.007,border)
    for j in range(12,43,4):bead('Inset',a[5,side*j],(.01,.01,.01),seal)
def wing_end(rows,side):
    p=rows[-1,43]
    bead('Position lens',p,(.119,.05,.037),red if side<0 else green)
    pipe('Capped edge',rows[-1,3:109],.012,border)
def taper(rows,side):
    for k in [14,30,46,67]:
        pipe('Paint boundary',rows[k,8:73],.007,ink)
    for j in range(24,96,7):
        bead('Flush fitting',rows[j,81],(.016,.018,.009),titanium)
airframe(3,'Argent',(5.,17.54,0.),(.309,.326,.352),(.147,.163,.194),(.486,.489,.471))
body=shell('Faceted spine',[(0,0,-.14,.013,.016,.964),(.654,0,-.081,.322,.196,.983),(1.713,0,.023,.609,.421,1.071),(2.77,0,.07,.793,.543,1.097),(4.265,0,.141,.941,.679,1.126),(5.09,0,.162,1.062,.762,1.05),(6.273,0,.149,1.359,.928,.934),(8.33,0,.103,1.967,.977,.91),(11.731,0,.009,2.331,.977,.739),(14.37,0,-.033,2.036,.783,.683),(16.34,0,-.111,1.612,.568,.533),(17.61,0,-.15,.192,.213,.661)],n=299,k=128,style=painted)
detail(body,[2.53,3.133,5.23,7.713,8.955,12.313,14.851])
dome([(2.678,0,.601,.068,.026,.839),(3.314,0,.703,.386,.343,.848),(4.269,0,.876,.516,.633,.901),(4.885,0,.928,.506,.647,.916),(5.81,0,.991,.38,.399,.963),(6.241,0,1.026,.108,.061,.994)],glass,[5.792,5.84])
shell('Fairing ridge',[(5.642,0,.872,.351,.526,.952),(6.869,0,.884,.659,.444,.938),(8.4,0,.838,.739,.265,.928),(12.92,0,.694,.466,.191,.894),(15.39,0,.545,.12,.057,.787)],skin)
for side in (-1,1):
    y=side*1.044
    inletrow=shell('Shoulder fold',[(5.235,side*1.367,-.202,.608,.645,.473),(6.761,side*1.562,-.138,.69,.784,.611),(9.875,side*1.771,-.11,.784,.821,.753),(13.186,side*1.736,-.064,.729,.749,.751),(15.74,side*1.616,-.126,.626,.397,.562),(17.38,side*1.502,-.063,.314,.132,.651)],n=152,style=painted)
    lip_detail(inletrow,side)
    shell('Outer chine',[(3.46,side*.716,.171,.078,.049,.76),(4.828,side*1.01,.212,.459,.143,.684),(5.344,side*1.272,.338,.793,.14,.728),(6.22,side*1.512,.392,.881,.204,.756),(9.14,side*1.674,.275,.517,.201,.83)],skin)
    foil('Leading fillet',side,[(.984,4.104,9.51,.238,.893),(1.719,4.932,9.637,.274,.755),(2.11,5.247,8.925,.283,.498),(2.622,7.81,9.12,.224,.176)],.176)
    w=foil('Diamond wing',side,[(1.491,6.281,15.281,.206,1.009),(2.519,7.267,15.07,.178,.876),(5.53,10.154,13.969,.12,.48),(6.636,11.216,13.022,.089,.279),(6.757,11.594,12.746,.067,.156)],.283,painted=True)
    taper(w,side);wing_end(w,side)
    foil('Tailplane',side,[(1.196,13.81,18.527,-.097,.91),(2.213,14.694,18.856,-.089,.784),(3.665,16.158,18.339,-.113,.48),(4.346,16.906,17.709,-.106,.219)],.146,painted=True)
    foil('Canted fin',side,[(.033,11.993,16.799,1.692,.99),(.759,12.855,16.837,1.936,.814),(2.712,14.439,16.797,2.608,.463),(3.311,14.989,16.517,2.838,.204)],.155,True,True)
    shell('Rear shoulder',[(9.247,y,.231,.411,.41,.762),(11.514,y,.119,.817,.845,.796),(13.957,y,.054,.863,.856,.77),(16.346,y,-.031,.753,.735,.634),(16.905,y,-.094,.74,.616,.52)],skin)
    b=shell('Rectangular rear edge',[(16.026,y,-.069,.794,.474,.43),(16.743,y,-.086,.779,.486,.391),(17.326,y,-.111,.728,.438,.341),(17.847,y,-.135,.696,.366,.292)],burnt,37)
    for j in (16.795,17.34,17.812):seam(b,j,.012,titanium)
    shell('Inset',[(17.847,y,-.137,.67,.344,.33),(17.862,y,-.137,.652,.329,.362)],void,3)
    for j in range(9):pipe('Rear joint',b[:,j-4],.009,ink)
    bead('Tail root',(13.83,1.814*side,.398),(1.998,.189,.185),patch)
    for j in range(5):
        pipe('Shoulder grille',inletrow[33+j,side*np.arange(5,13)],.011,ink)

airframe(4,'Meridian',(28.,-19.7,0.),(.271,.309,.341),(.174,.212,.242),(.352,.396,.433))
body=shell('Rounded body',[(0,0,-.124,.014,.012,1),(.944,0,-.049,.347,.331,.991),(2.331,0,.039,.563,.532,.95),(3.762,0,.14,.64,.589,.977),(5.576,0,.217,.763,.672,.909),(7.651,0,.187,.86,.836,.816),(10.424,0,.019,.921,.886,.878),(12.276,0,-.073,.827,.829,.933),(13.71,0,-.104,.677,.673,.982),(14.13,0,-.095,.587,.59,.99)],n=301,style=lambda x,y,z:np.where(x<2.256,1,np.where((x>6.4)&(z>.46),2,0)))
detail(body,[2.248,2.978,5.42,6.713,7.608,9.156,10.79,12.725,13.678])
dome([(2.583,0,.523,.068,.037,.882),(3.294,0,.716,.438,.398,.963),(3.938,0,.805,.484,.609,.978),(4.597,0,.83,.481,.557,.958),(5.344,0,.902,.386,.316,.953),(5.944,0,.924,.146,.051,.967)],gold,[4.96,5.019])
shell('Raised dorsal deck',[(5.232,0,.776,.312,.424,.958),(6.651,0,.777,.538,.389,.976),(8.948,0,.796,.436,.252,.984),(10.596,0,.685,.346,.223,.86),(12.081,0,.556,.166,.099,.959)],skin)
intake_body=shell('Ventral fairing',[(3.956,0,-.613,.669,.379,.801),(4.436,0,-.571,.712,.48,.763),(6.061,0,-.542,.802,.579,.796),(8.984,0,-.396,.798,.637,.903),(11.251,0,-.277,.433,.416,.976)],border)
inlet(intake_body)
pipe('Lower rim',intake_body[0],.021,border,True)
foil('Single swept fin',1,[(.521,8.796,13.96,0,1.),(1.015,10.412,13.72,0,.812),(3.163,12.272,13.956,0,.434),(3.441,12.533,13.946,0,.231)],.154,True)
bead('Tail fillet',(11.831,0,.786),(2.029,.25,.39),skin)
bead('Tip molding',(13.389,0,3.44),(.832,.099,.103),patch)
collar(0,-.106,14.951,.631)
for side in (-1,1):
    foil('Wing shoulder',side,[(.448,3.555,12.377,.161,.93),(.754,4.024,12.577,.195,.821),(1.046,5.01,12.443,.187,.632),(1.332,6.488,11.328,.123,.491),(1.666,6.878,10.931,.074,.315)],.306,painted=True)
    w=foil('Swept wing',side,[(.711,5.696,11.419,.131,1.),(1.542,6.327,11.365,.113,.828),(4.91,8.934,10.603,.048,.226),(4.958,8.983,10.519,.032,.126)],.204,painted=True)
    wing_end(w,side);taper(w,side)
    foil('Aft stabilizer',side,[(.568,10.913,14.559,-.066,.948),(1.129,11.172,14.696,-.138,.731),(2.73,12.792,14.316,-.347,.323),(2.898,13.075,14.047,-.423,.182)],.121)
    foil('Belly strake',side,[(-1.398,11.423,12.336,.881,.183),(-.53,10.012,12.187,.518,.741)],.066,True)
    shell('Wing root fairing',[(5.136,side*.672,.123,.098,.084,.812),(7.72,side*.854,.139,.452,.276,.819),(10.71,side*.945,.107,.396,.263,.816),(12.952,side*.768,-.027,.141,.11,.846),(13.655,side*.666,-.078,.086,.076,.91)],patch)
    for j in range(4):bead('Small flush panel',(6.91+.114*j,.764*side,.464),(.036,.018,.034),titanium)
    panel('Fin flash',(12.853,.106*side,2.987),(1,0,0),(0,0,side),.498,.111,cream)
airframe(5,'Boreal',(28.,.77,0.),(.296,.417,.534),(.117,.205,.267),(.582,.686,.721))
body=shell('Blended hull',[(0,0,.019,.018,.015,.997),(1.671,0,.099,.471,.414,.967),(3.296,0,.167,.681,.624,.954),(4.779,0,.223,.733,.682,.976),(6.361,0,.202,.877,.731,.954),(8.424,0,.069,1.179,.809,.879),(10.192,0,.011,1.792,.832,.836),(12.01,0,-.068,2.227,.768,.748),(15.251,0,-.128,2.265,.617,.701),(17.519,0,-.078,1.833,.389,.776),(19.441,0,-.083,.756,.277,.879),(21.717,0,-.124,.147,.157,.986),(21.996,0,-.133,.06,.063,.967)],n=349,k=132,style=lambda x,y,z:np.where((x<3.02)|(z<-.14),2,painted(x,y,z)))
detail(body,[3.032,4.121,6.04,8.079,9.852,12.429,14.392,16.363,18.359])
dome([(3.134,0,.724,.039,.043,.876),(3.961,0,.86,.428,.469,.929),(4.884,0,.966,.509,.631,.98),(5.691,0,1.028,.478,.569,.936),(6.37,0,1.017,.392,.362,.95),(6.938,0,.988,.063,.066,.999)],glass,[4.253,4.30,6.323])
shell('Dorsal fairing',[(6.157,0,.898,.34,.513,.823),(7.483,0,.792,.636,.438,.917),(9.843,0,.684,.704,.231,.913),(12.178,0,.556,.471,.188,.942),(16.476,0,.449,.261,.077,.932)],skin)
for side in (-1,1):
    y=1.497*side
    foil('Long curved shoulder',side,[(.596,5.669,16.472,.23,1.),(1.099,6.373,17.174,.199,.861),(1.78,7.529,17.41,.122,.826),(2.381,8.737,16.588,.102,.693),(3.039,9.613,15.719,.055,.348)],.416,painted=True)
    w=foil('Swept wing',side,[(1.57,7.916,16.984,.101,1.),(2.678,9.314,16.638,.086,.798),(4.876,11.727,16.337,.023,.561),(7.127,14.145,16.024,-.101,.241),(7.291,14.381,15.988,-.119,.105)],.274,painted=True)
    wing_end(w,side);taper(w,side)
    foil('Swept tailplane',side,[(1.716,15.779,20.04,-.098,.989),(2.639,16.156,20.417,-.129,.876),(4.126,17.929,20.236,-.204,.484),(4.849,18.832,19.973,-.296,.201)],.153,painted=True)
    foil('Twin fins',side,[(.104,13.988,18.881,1.924,1.),(.988,14.874,18.938,2.018,.764),(3.624,16.682,19.486,2.368,.416),(4.064,16.989,19.37,2.42,.168)],.161,True,True)
    pod=shell('Lower contour',[(7.937,side*1.112,-.641,.694,.593,.481),(9.577,side*1.174,-.612,.748,.698,.484),(12.674,side*1.288,-.537,.823,.786,.697),(15.777,y,-.361,.832,.835,.859),(18.059,y,-.279,.771,.752,.993),(19.439,y,-.277,.684,.679,.999)],border,n=201)
    lip_detail(pod,side)
    for x in (8.994,10.679,13.636,16.55,17.89,18.61):seam(pod,x)
    shell('Fin blend',[(12.175,y,.13,.179,.163,.941),(14.617,side*1.79,.23,.588,.532,.89),(16.341,side*1.857,.228,.437,.509,.94),(18.71,side*1.85,.064,.179,.193,.881)],patch)
    collar(y,-.277,20.239,.738)
    bead('Fin tip',(18.217,side*2.425,4.053),(1.248,.067,.095),border)
    foil('Small lower vane',side,[(-1.416,17.852,18.841,2.243,.206),(-.334,16.016,18.461,2.058,.837)],.074,True)
    for j in range(6):
        pipe('Underbody rib',pod[27+j,side*np.arange(19,38)],.009,ink)
# Keep all skins closed, consistently wound and editable without any external assets.
for o in scene.objects:
    if o.type!='MESH':continue
    bm=bmesh.new();bm.from_mesh(o.data)
    if bm.calc_volume(signed=True)<0:
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(o.data)
    bm.free();o.data.update()
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type!='VIEW_3D':continue
        space=area.spaces.active
        space.overlay.show_overlays=False
        space.shading.type='SOLID'
        space.shading.light='STUDIO'
        space.shading.color_type='MATERIAL'
        space.shading.show_cavity=True;space.shading.cavity_type='BOTH'
        space.region_3d.view_perspective='ORTHO'
        space.region_3d.view_rotation=Quaternion((1,0,0),radians(23))@Quaternion((0,0,1),radians(-7))
        space.region_3d.view_location=Vector((14,-1.5,0))
        space.region_3d.view_distance=59.
for c in scene.collection.children:
    print(c.name,len(c.objects),sum(len(o.data.polygons) for o in c.objects if o.type=='MESH'))
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
