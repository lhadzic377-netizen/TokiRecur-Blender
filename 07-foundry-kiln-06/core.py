import bpy, math, random, os, sys
import numpy as np
from pathlib import Path
from mathutils import Vector as V, Matrix as M, Quaternion as Q, Euler
from math import pi,cos,sin,radians,sqrt
P=Path(__file__).parent
assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.name='KILN  /  Breakers yard'
rng=random.Random(804)
S.unit_settings.system='METRIC'
def addnode(t,n,x,y):
    a=t.nodes.new('ShaderNode'+n);a.location=(x,y);return a
def mathop(t,mode,a,b,x,y):
    n=addnode(t,'Math',x,y);n.operation=mode
    for i,v in enumerate([a,b]):
        if isinstance(v,(int,float)):n.inputs[i].default_value=v
        else:t.links.new(v,n.inputs[i])
    return n.outputs[0]
def img(src):
    im=bpy.data.images.load(str(src),check_existing=True)
    if not im.packed_file:im.pack()
    return im
def flat(name,c,r=.43,m=.5):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True;mat.diffuse_color=(*c,1.)
    b=mat.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*c,1)
    b.inputs['Metallic'].default_value=m;b.inputs['Roughness'].default_value=r
    return mat
def glow(name,c,power):
    a=flat(name,c,.19,.39);b=a.node_tree.nodes['Principled BSDF']
    b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=power
    return a
def worn(name,c,metal=.46,rough=.393,cut=.451,scale=.92,slab=False):
    a=flat(name,c,rough,metal);t=a.node_tree;b=t.nodes['Principled BSDF'];ln=t.links.new
    coord=addnode(t,'TexCoord',-1640,175)
    v=addnode(t,'VectorMath',-1430,167);v.operation='SCALE'
    ln(coord.outputs['Object'],v.inputs[0]);v.inputs['Scale'].default_value=scale
    n=addnode(t,'ObjectInfo',-1630,-169)
    offset=addnode(t,'VectorMath',-1230,180);offset.operation='ADD'
    ln(v.outputs[0],offset.inputs[0]);ln(n.outputs['Random'],offset.inputs[1])
    tex=addnode(t,'TexImage',-1031,135);tex.projection='BOX';tex.projection_blend=.22
    tex.image=img(P/('Foundry_floor_4K.png' if slab else 'MillScale_4K.png'));tex.image.colorspace_settings.name='Non-Color'
    ln(offset.outputs[0],tex.inputs[0])
    sep=addnode(t,'SeparateColor',-753,151);ln(tex.outputs[0],sep.inputs[0])
    ramp=addnode(t,'ValToRGB',-508,354)
    for k,r in enumerate([.311,1.52] if not slab else [.111,1.72]):
        ramp.color_ramp.elements[k].color=(*(min(.998,col*r) for col in c),1)
        ramp.color_ramp.elements[k].position=(.116,.821)[k]
    ln(sep.outputs[0],ramp.inputs[0])
    if slab:
        ln(ramp.outputs[0],b.inputs[0])
        wet=addnode(t,'ValToRGB',-451,88)
        wet.color_ramp.elements[0].position=.393;wet.color_ramp.elements[0].color=(.102,.102,.102,1)
        wet.color_ramp.elements[1].position=.517;wet.color_ramp.elements[1].color=(.832,.832,.832,1)
        ln(sep.outputs[1],wet.inputs[0]);ln(wet.outputs[0],b.inputs['Roughness'])
    else:
        r=addnode(t,'ValToRGB',-493,-32)
        for k,q in enumerate([cut+.078,cut+.172]):
            r.color_ramp.elements[k].position=q
        ln(sep.outputs[2],r.inputs[0])
        mix=addnode(t,'MixRGB',-174,332);ln(r.outputs[0],mix.inputs[0])
        ln(ramp.outputs[0],mix.inputs[1]);mix.inputs[2].default_value=(.24,.225,.191,1) if cut<.29 else (.093,.073,.046,1)
        ln(mix.outputs[0],b.inputs[0])
        rn=mathop(t,'MULTIPLY',sep.outputs[1],.59,-382,-211)
        ln(mathop(t,'ADD',rn,rough-.254,-190,-128),b.inputs['Roughness'])
        ln(mathop(t,'MAXIMUM',r.outputs[0],metal,-175,64),b.inputs['Metallic'])
    bmp=addnode(t,'Bump',-105,-339)
    bmp.inputs['Distance'].default_value=.088 if slab else .0033
    bmp.inputs['Strength'].default_value=.68 if slab else .42
    if not slab:bmp.invert=True
    ln(sep.outputs[2],bmp.inputs['Height']);ln(bmp.outputs[0],b.inputs['Normal'])
    return a
orange=worn('Kiln vermilion • enamel',(.707,.117,.027),.357,.346,.326)
gold=worn('Sunburn • enamel',(.797,.241,.029),.382,.368,.337)
ox=worn('Oxide • deeper paint',(.304,.041,.014),.47,.45,.389)
ivory=worn('Faded ivory paint',(.784,.711,.529),.301,.412,.347)
navy=worn('Deep Atlantic • paint',(.026,.093,.112),.51,.376,.363)
black=worn('Blackened steel',(.021,.028,.037),.738,.402,.432)
iron=worn('Forged grey',(.077,.092,.097),.734,.327,.394)
grey=worn('Worn manganese',(.198,.215,.223),.724,.413,.398)
nickel=worn('Polished edges',(.381,.389,.361),.857,.236,.516)
copper=worn('Aged bronze',(.431,.212,.064),.828,.291,.411)
edge=worn('Exposed primer • scuff',(.077,.058,.037),.671,.32,.173,1.02)
rubber=worn('Carbon tread',(.017,.019,.021),.028,.695,.659,.556)
rub=flat('Rubber gasket',(.007,.008,.011),.604,.062)
deep=flat('Black recess',(.002,.004,.005),.681,.064)
chrome=flat('Shaft • turned alloy',(.498,.534,.536),.184,.949)
glass=flat('Tinted work glass',(.009,.032,.033),.113,.548)
cyan=glow('Ion blue • lenses',(.009,.801,1.),5.95)
core=glow('Blue arc • inner',(.173,.857,1.),10)
amber=glow('Marker light',(1.,.139,.009),4.58)
beam=glow('Warm work lamps',(1.,.71,.334),5.77)
small=glow('Dim status',(.023,.522,.677),2.118)
stencil=flat('Stencil enamel',(.864,.814,.683),.58,.1)
paints=[orange,gold,ivory,navy,ox]
def collection(name,base=None):
    c=bpy.data.collections.new(name)
    (base if base else S.collection).children.link(c)
    return c
model=collection('KILN  06    |    mobile salvage unit')
part=None;origin=V()
pivots={}
def put(name,data,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data);C.objects.link(o)
    if part:
        o.parent=part;o.location=V(loc)-origin
    else:o.location=loc
    return o
def joint(name,p,parent=None,container=None):
    global C,part,origin
    C=collection(name,container if container else model)
    part=bpy.data.objects.new(name+'  •  pivot',None);C.objects.link(part)
    part.empty_display_type='CIRCLE';part.empty_display_size=.27
    if parent:
        part.parent=parent;part.location=V(p)-pivots[parent]
    else:part.location=p
    origin=V(p);pivots[part]=origin.copy()
    return part
def static(name,container):
    global C,part,origin
    C=collection(name,container);part=None;origin=V()
def shape(name,vs,fs,m,loc=(0,0,0),rotation=None,b=.0,rounding=3,soft=False):
    me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.materials.append(m)
    me.update();o=put(name,me,loc)
    if rotation is not None:
        o.rotation_mode='QUATERNION';o.rotation_quaternion=rotation if isinstance(rotation,Q) else Euler(rotation).to_quaternion()
    if soft:me.polygons.foreach_set('use_smooth',np.ones(len(fs),bool))
    if b>0:
        be=o.modifiers.new('Rolled edge','BEVEL');be.width=b;be.segments=rounding;be.harden_normals=True
        be.angle_limit=.36
        if m in paints or m in (grey,iron,black):
            me.materials.append(edge if m in paints else nickel if m==grey else grey)
            be.material=1 if b<.037 else -1
        if rounding>1:
            wn=o.modifiers.new('Face weighting','WEIGHTED_NORMAL');wn.keep_sharp=True
    return o
def box(p,size,m,b=.024,rot=None,name='Housing',steps=3):
    x,y,z=np.array(size)*.5
    pts=[(i*x,j*y,k*z) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
    return shape(name,pts,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)],m,p,rot,b,steps)
def plate(pts,y,d,m,b=.02,slant=0,name='Armor',mirror=1,pitch=0):
    v=np.array(pts,float);v[:,0]*=mirror
    if np.sum(v[:,0]*np.roll(v[:,1],-1)-v[:,1]*np.roll(v[:,0],-1))<0:v=v[::-1]
    n=len(v);cx,cz=v.mean(0)
    yc=y+slant*(v[:,0]*mirror-cx*mirror)+pitch*(v[:,1]-cz)
    vs=[(x-cx,a-y+t,z-cz) for t in (0,d) for (x,z),a in zip(v,yc)]
    fs=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]+[(j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n)]
    return shape(name,vs,fs,m,(cx,y,cz),b=b)
def slab(x,z,w,h,y,d,m,b=.018,corner=.12,name='Inset panel'):
    a=w*.5;c=h*.5;r=min(corner,w*.33,h*.33)
    return plate([(x+u,z+v) for u,v in [(-a+r,-c),(a-r,-c),(a,-c+r),(a,c-r),(a-r,c),(-a+r,c),(-a,c-r),(-a,-c+r)]],y,d,m,b,name=name)
def rod(p,q,r,m,n=32,b=.008,r2=None,name='Bearing'):
    p,q=V(p),V(q);vec=q-p;h=vec.length*.5;R=vec.to_track_quat('Z','Y')
    pts=[(a*cos(i*2*pi/n),a*sin(i*2*pi/n),z) for z,a in [(-h,r),(h,r if r2 is None else r2)] for i in range(n)]
    fs=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(range(n,2*n)),tuple(range(n-1,-1,-1))]
    o=shape(name,pts,fs,m,(p+q)*.5,R,b,2)
    if n>10:
        for poly in o.data.polygons[:n]:poly.use_smooth=True
    return o
def beamseg(p,q,w,d,m,b=.02,name='Frame'):
    p,q=V(p),V(q)
    return box((p+q)*.5,(w,d,(q-p).length),m,b,(q-p).to_track_quat('Z','Y'),name)
def hose(pts,r,m=black,name='Flexible loom',smooth=True):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=7;c.bevel_depth=r;c.bevel_resolution=3;c.use_fill_caps=True
    c.materials.append(m)
    sp=c.splines.new('BEZIER' if smooth else 'POLY')
    if smooth:
        sp.bezier_points.add(len(pts)-1)
        for pt,p in zip(sp.bezier_points,pts):
            pt.co=p;pt.handle_left_type='AUTO';pt.handle_right_type='AUTO'
    else:
        sp.points.add(len(pts)-1)
        for pt,p in zip(sp.points,pts):pt.co=(*p,1)
    return put(name,c)
front=V((0,-1,0));up=V((0,0,1));right=V((1,0,0))
def disc(p,r,thick,m,axis=front,n=48,b=.009,name='Bushing'):
    a=V(axis).normalized()*thick*.5
    return rod(V(p)-a,V(p)+a,r,m,n,b,name=name)
def torus(p,r,t,m,axis=front,steps=64,n=10,name='Rolled rim',start=0,end=2*pi):
    vs=[];fs=[]
    closed=abs(end-start-2*pi)<.0001
    for i in range(steps+1-int(closed)):
        a=start+i*(end-start)/steps
        for j in range(n):
            k=j*2*pi/n;rad=r+t*cos(k)
            vs.append((rad*cos(a),rad*sin(a),t*sin(k)))
            if i<steps:
                h=i*n+j;v=i*n+(j+1)%n
                fs.append((h,(h+n)%(n*steps if closed else n*(steps+1)),(v+n)%(n*steps if closed else n*(steps+1)),v))
    return shape(name,vs,fs,m,p,V(axis).to_track_quat('Z','Y'),soft=True)
def bolt(p,r=.03,axis=front,m=nickel):
    p=V(p);v=V(axis).normalized()
    disc(p,r*1.35,.014,rub,v,12,.001,'Washer')
    disc(p+v*.014,r,.029,m,v,6,.003,'Hex bolt')
def hub(p,axis,r,stroke=None):
    p=V(p);v=V(axis).normalized();q=v.to_track_quat('Z','Y')
    for a,b,t,m in [(0,1,.19,black),(.105,.906,.118,stroke or grey),(.182,.726,.062,rub),(.209,.58,.088,iron),(.272,.359,.096,nickel),(.335,.274,.077,black)]:
        disc(p+v*r*a,b*r,t*r,m,v,48,.012*r)
    torus(p+v*r*.235,.559*r,.027*r,copper,v)
    for a in np.arange(8)*pi/4:
        bolt(p+v*r*.183+q@V((.792*r*cos(a),.792*r*sin(a),0)),.063*r,v)
def ram(p,q,r,coat=iron):
    p,q=V(p),V(q);d=q-p
    rod(p,q,r*.574,chrome)
    rod(p,p+d*.616,r,coat,32,.012,name='Hydraulic cylinder')
    for a,width,size,m in [(.035,.094,1.17,black),(.156,.044,1.078,grey),(.55,.097,1.15,nickel),(.622,.019,1.094,rub),(.902,.067,.844,iron),(.965,.055,1.,copper)]:
        rod(p+a*d,p+(a+width)*d,r*size,m,28,.004)
def vent(x,y,z,w,h,qty,angle=0):
    slab(x,z,w,h,y,.086,deep,.009,.083,'Recessed louvre')
    for j in range(qty):
        box((x,y-.019,z+h*((j+.55)/qty-.5)),(w*.872,.084,h/qty*.412),iron,.008,(.29,0,angle),'Grille blade',2)
def wheel(p,r,w,side=1):
    p=V(p);a=right*side
    disc(p,.93*r,w*.88,rubber,a,72,.083*r,'All terrain carcass')
    for j in range(36):
        phi=j*pi/18
        for k in (-1,1):
            center=p+V((k*w*.228,-sin(phi)*.94*r,cos(phi)*.94*r))
            box(center,(w*.476,.132*r,.129*r),rubber,.012,Q(right,phi)@Q(up,k*.206),'Tread lug',2)
    for sign in [-1,1]:
        t=p+a*sign*w*.412
        torus(t,.792*r,.082*r,rubber,a)
        torus(t+a*sign*.054,.69*r,.024*r,iron,a)
        disc(t+a*sign*.036,.564*r,.068,iron,a,48,.013)
        torus(t+a*sign*.067,.54*r,.031*r,grey,a)
        if sign==1:hub(t+a*.062,a,.392*r,ox)
fonts={}
def marking(p,txt,size,m=stencil,rot=0,slant=0):
    f=bpy.data.curves.new('Marking','FONT')
    if 'DIN' not in fonts:
        fonts['DIN']=bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf') if Path('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf').is_file() else bpy.data.fonts[0]
    f.font=fonts['DIN'];f.body=txt;f.align_x='CENTER';f.align_y='CENTER';f.size=size;f.extrude=.0007;f.materials.append(m)
    o=put('Enamel • '+txt,f,p)
    o.rotation_mode='QUATERNION';o.rotation_quaternion=Q(up,slant)@Q(front,rot)@Q(right,pi/2)
    return o
def stripes(x,z,y,w,h,count,sign=1):
    box((x,y,z),(w,.019,h),gold,.004)
    pitch=w/(count+.62)
    for j in range(count):
        xx=x-w/2+pitch*(.13+j)
        pts=[(xx,z-h*.493),(xx+.484*pitch,z-h*.493),(xx+1.067*pitch,z+h*.493),(xx+.57*pitch,z+h*.493)]
        plate(pts,y-.012,.009,black,.001)
def studs(x,y,z,w,h,r=.026):
    for a in (-1,1):
        for b in (-1,1):bolt((x+a*w*.5,y,z+b*h*.5),r)
