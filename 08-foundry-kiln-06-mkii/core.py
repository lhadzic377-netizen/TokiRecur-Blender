import bpy, math, random, os, sys
import numpy as np
from pathlib import Path
from mathutils import Vector as V, Matrix as M, Quaternion as Q, Euler
from math import pi,cos,sin,radians,sqrt
P=Path(__file__).parent
assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.name='KILN 06 Mk II | Rainbreak'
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
def mix(t,col1,col2,f,x,y):
    n=addnode(t,'MixRGB',x,y)
    for v,port in [(f,0),(col1,1),(col2,2)]:
        if isinstance(v,tuple):n.inputs[port].default_value=(*v,1.)
        else:t.links.new(v,n.inputs[port])
    return n.outputs[0]
def levels(t,socket,lo,hi,x,y,low=0,high=1):
    n=addnode(t,'MapRange',x,y)
    for port,v in enumerate((lo,hi,low,high),1):n.inputs[port].default_value=v
    t.links.new(socket,n.inputs[0]);return n.outputs[0]
def worn(name,c,metal=.46,rough=.393,cut=.451,scale=.905,slab=False):
    a=flat(name,c,rough,metal);t=a.node_tree;b=t.nodes['Principled BSDF'];ln=t.links.new
    b.location=(440,120);t.nodes.get('Material Output').location=(756,120)
    coord=addnode(t,'TexCoord',-1830,156)
    v=addnode(t,'VectorMath',-1610,171);v.operation='SCALE'
    ln(coord.outputs['Object'],v.inputs[0]);v.inputs['Scale'].default_value=scale
    n=addnode(t,'ObjectInfo',-1651,-174)
    offset=addnode(t,'VectorMath',-1370,180);offset.operation='ADD'
    ln(v.outputs[0],offset.inputs[0]);ln(n.outputs['Random'],offset.inputs[1])
    def image_nodes(label,y):
        tex=addnode(t,'TexImage',-1159,y);tex.projection='BOX';tex.projection_blend=.233
        tex.image=img(P/(label+'.png'));tex.image.colorspace_settings.name='Non-Color'
        ln(offset.outputs[0],tex.inputs[0])
        sep=addnode(t,'SeparateColor',-874,y);ln(tex.outputs[0],sep.inputs[0])
        return tuple(sep.outputs)
    ispaint=metal<.6 and metal>.1 and not slab
    pig,sheen,defect=image_nodes('Rain' if slab else 'Enamel' if ispaint else 'Metal',331)
    bump=addnode(t,'Bump',197,-383)
    bump.inputs['Distance'].default_value=.037 if slab else (.0054 if ispaint else .0025)
    bump.inputs['Strength'].default_value=.681 if slab else .43
    if slab:
        dry=levels(t,sheen,.424,.487,-555,352)
        tone=mix(t,tuple(.18*i for i in c),tuple(1.97*i for i in c),pig,-355,68)
        ln(mix(t,(.014,.018,.022),tone,dry,92,196),b.inputs[0])
        ln(levels(t,dry,0,1,-133,-71,.081,.83),b.inputs['Roughness'])
        ln(levels(t,dry,0,1,102,-154,.91,0),b.inputs['Coat Weight'])
        b.inputs['Coat Roughness'].default_value=.066
        relief=mix(t,(.48,.48,.48),defect,dry,-264,-482)
        ln(relief,bump.inputs['Height'])
    elif ispaint:
        height,freckle,salt=image_nodes('Relief',-162)
        wear=addnode(t,'Attribute',-903,657);wear.attribute_name='Chafe'
        raw=mathop(t,'MULTIPLY',wear.outputs['Fac'],.596,-724,592)
        exposed=mathop(t,'ADD',raw,defect,-517,587)
        pitted=mathop(t,'ADD',exposed,freckle,-319,588)
        scrape=levels(t,pitted,1.038,1.193,-75,641)
        scratch=levels(t,pitted,.918,1.05,-88,894)
        tint=levels(t,pig,.17,.844,-645,371,.193,.776)
        tone=mix(t,tuple(i*.361 for i in c),tuple(min(i*1.51,.995) for i in c),tint,-396,371)
        rust=mix(t,(.042,.026,.014),(.262,.083,.021),freckle,-421,115)
        under=mix(t,tone,rust,scratch,-145,347)
        steel=mix(t,(.084,.087,.081),(.411,.368,.298),salt,-294,-203)
        ln(mix(t,under,steel,scrape,137,303),b.inputs[0])
        ln(levels(t,scrape,0,1,148,598,.093,.91),b.inputs['Metallic'])
        ln(levels(t,sheen,.23,.735,-137,54,rough-.134,rough+.201),b.inputs['Roughness'])
        ln(levels(t,scrape,0,1,137,13,.18,.013),b.inputs['Coat Weight'])
        b.inputs['Coat Roughness'].default_value=.296
        ln(mathop(t,'SUBTRACT',height,mathop(t,'MULTIPLY',scrape,.52,-383,-493),-164,-481),bump.inputs['Height'])
    else:
        n1=levels(t,pig,.159,.861,-609,424,.115,.788)
        base=mix(t,tuple(.25*i for i in c),tuple(min(i*1.769,.99) for i in c),n1,-209,249)
        ln(base,b.inputs[0])
        ln(levels(t,sheen,.124,.805,-349,-68,rough-.182,rough+.158),b.inputs['Roughness'])
        ln(defect,bump.inputs['Height'])
    ln(bump.outputs[0],b.inputs['Normal'])
    return a
orange=worn('Kiln vermilion • enamel',(.612,.095,.016),.357,.346,.326)
gold=worn('Sunburn • enamel',(.731,.197,.029),.382,.368,.337)
ox=worn('Oxide • deeper paint',(.304,.041,.014),.47,.45,.389)
ivory=worn('Faded ivory paint',(.784,.711,.529),.301,.412,.347)
navy=worn('Deep Atlantic • paint',(.022,.075,.087),.51,.376,.363)
black=worn('Blackened steel',(.021,.028,.037),.738,.402,.432)
iron=worn('Forged grey',(.077,.092,.097),.734,.327,.394)
grey=worn('Worn manganese',(.198,.215,.223),.724,.413,.398)
nickel=worn('Polished edges',(.316,.322,.312),.857,.236,.516)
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
        be=o.modifiers.new('Rolled edge','BEVEL');be.width=b;be.segments=rounding+2;be.harden_normals=True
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
    if b>=.021 and d>.115 and all(x not in name for x in ('Outer guard','Cheekbone','Respirator')):return cast_skin(name,pts,y,d,m,b,slant,pitch,mirror)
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
    if n>=12:n=max(48,int(n*1.75))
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
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=16;c.bevel_depth=r;c.bevel_resolution=6;c.use_fill_caps=True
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
    steps=max(steps,64);n=max(n,12)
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
def socket(p,axis,r,m,style=0):
    p=V(p);a=V(axis).normalized();rot=a.to_track_quat('Z','Y')
    steps=36
    points=[];faces=[];mats=[]
    for j,(rad,d,hexagon,idx) in enumerate([(.96,0,0,0),(1.,.041,0,0),(1.,.205,0,0),(.93,.277,0,1),(.577,.277,1,0),(.504,.212,1,1),(.504,.021,1,2),(.133,.019,0,2)]):
        for i in range(steps):
            theta=i*2*pi/steps
            f=rad*(.866025/cos((theta+pi/6)%(pi/3)-pi/6) if hexagon else 1)
            points.append((r*f*cos(theta),r*f*sin(theta),r*d))
            h=j*steps+i;k=j*steps+(i+1)%steps
            if j:
                faces.append([h-steps,k-steps,k,h]);mats.append(idx)
    faces.extend([list(range(steps-1,-1,-1)),list(range(steps*7,steps*8))]);mats.extend([0,2])
    o=shape('Recessed socket',points,faces,m,p,rot)
    o.data.materials.append(grey if m==nickel else nickel);o.data.materials.append(deep)
    o.data.polygons.foreach_set('material_index',np.array(mats,'i'))
def bolt(p,r=.03,axis=front,m=nickel):
    p=V(p);v=V(axis).normalized()
    disc(p,r*1.39,.013,black,v,32,.002,'Belleville washer')
    socket(p+v*.007,v,r*1.032,m)
def hub(p,axis,r,stroke=None):
    p=V(p);v=V(axis).normalized();q=v.to_track_quat('Z','Y')
    for a,b,t,m in [(0,1,.19,black),(.105,.906,.118,stroke or grey),(.182,.726,.062,rub),(.209,.58,.088,iron),(.272,.359,.096,nickel),(.335,.274,.077,black)]:
        disc(p+v*r*a,b*r,t*r,m,v,96,.014*r,'Spun hub')
    for a,b,t,m in [(.167,.884,.018,nickel),(.193,.712,.015,grey),(.235,.559,.027,copper),(.261,.424,.022,rub),(.321,.316,.014,chrome),(.369,.243,.018,grey)]:
        arch(p+v*r*a,v,b*r,t*r,m,96,10)
    for a in np.arange(8)*pi/4:
        bolt(p+v*r*.176+q@V((.792*r*cos(a),.792*r*sin(a),0)),.061*r,v)
    for a in np.arange(24)*pi/12:
        x=p+v*r*.252+q@V((.477*r*cos(a),.477*r*sin(a),0))
        box(x,(.103*r,.045*r,.029*r),black,.002,q@Q(up,a),'Bearing groove',2)
    socket(p+v*r*.376,v,r*.151,grey)
def ram(p,q,r,coat=iron):
    p,q=V(p),V(q);d=q-p;axis=d.normalized()
    rod(p,q,r*.579,chrome,72,.006)
    rod(p,p+d*.616,r,coat,64,.012,name='Hydraulic cylinder')
    for a,width,size,m in [(.035,.094,1.17,black),(.156,.044,1.078,grey),(.55,.097,1.15,nickel),(.622,.019,1.094,rub),(.902,.067,.844,iron),(.965,.055,1.,copper)]:
        rod(p+a*d,p+(a+width)*d,r*size,m,56,.004)
    for k in range(5):
        arch(p+d*(.667+.019*k),axis,.618*r,.073*r,rubber,48,9)
    for f in [.215,.261,.493,.543]:
        arch(p+d*f,axis,1.007*r,.042*r,nickel if f<.52 else black,48,10)
def wheel(p,r,w,side=1):
    p=V(p);a=right*side
    theta=np.linspace(0,2*pi,192,endpoint=False)
    rings=[]
    for x,rr in [(-.414,.49),(-.482,.596),(-.51,.66),(-.516,.732),(-.469,.836),(-.398,.901),(-.32,.919),(-.109,.922),(.109,.922),(.32,.919),(.398,.901),(.469,.836),(.516,.732),(.51,.66),(.482,.596),(.414,.49)]:
        rings.append(np.stack([np.full_like(theta,x*w),np.cos(theta)*r*rr,np.sin(theta)*r*rr],1))
    i=np.arange(16*192);j=i+1-(i%192==191)*192
    f=np.stack([i,j,(j+192)%len(i),(i+192)%len(i)],1)
    shape('Bulged tire casing',np.vstack(rings).tolist(),f.tolist(),rubber,p,soft=True)
    disc(p,r*.537,w*.883,iron,a,96,.017)
    for j in range(38):
        phi=j*2*pi/38
        for k in (-1,1):
            for l in [0,1]:
                ang=phi+k*(.028+.056*l)
                center=p+V((w*k*(.114+.224*l),-sin(ang)*(.958-.023*l)*r,cos(ang)*(.958-.023*l)*r))
                box(center,(w*.238,.116*r,.116*r),rubber,.012,Q(right,ang)@Q(up,k*.364),'Chevron lug',4)
            vec=p+V((k*w*.431,-sin(phi+.093*k)*.849*r,cos(phi+.093*k)*.849*r))
            box(vec,(w*.109,.091*r,.134*r),rubber,.009,Q(right,phi+.093*k)@Q(front,k*.461),'Tire shoulder',3)
    for sign in [-1,1]:
        b=a*sign
        for rad,x0,h,m in [(.736,.513,.009,rub),(.764,.508,.005,rub),(.682,.513,.008,rub),(.563,.444,.022,grey),(.502,.484,.037,nickel)]:
            arch(p+b*x0*w,b,rad*r,h*r,m,144,12,name='Molded sidewall')
        disc(p+b*w*.464,.503*r,.068,black,a,80,.013)
        for j in range(12):
            ang=j*pi/6
            box(p+b*w*.508+V((0,cos(ang)*r*.388,sin(ang)*r*.388)),(.094,.183*r,.069*r),grey,.014,Q(right,ang),'Cast spoke')
        hub(p+b*w*.546,b,.316*r,ox)
def vent(x,y,z,w,h,qty,angle=0):
    slab(x,z,w,h,y,.086,deep,.009,.083,'Recessed louvre')
    for j in range(qty):
        box((x,y-.019,z+h*((j+.55)/qty-.5)),(w*.872,.084,h/qty*.412),iron,.008,(.29,0,angle),'Grille blade',2)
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

def cast_skin(name,pts,y,depth,m,b,slant,pitch,mirror):
    v=np.array(pts,float);v[:,0]*=mirror
    if np.sum(v[:,0]*np.roll(v[:,1],-1)-v[:,1]*np.roll(v[:,0],-1))<0:v=v[::-1]
    center=v.mean(0);span=np.ptp(v,0);v-=center
    radius=min(.134,np.min(span)*.144,b*1.49)
    # Fillet the actual profile in its casting plane; edge wear follows the curved perimeter.
    points=[]
    for i,p in enumerate(v):
        prev=v[i-1];nxt=v[(i+1)%len(v)]
        l=np.linalg.norm(prev-p);r=np.linalg.norm(nxt-p)
        a=p+(prev-p)*min(.31,radius/l);d=p+(nxt-p)*min(.31,radius/r)
        e=nxt+(p-nxt)*min(.31,radius/r)
        for u in np.arange(0,1,.125):points.append(a*(1-u)**2+p*2*u*(1-u)+d*u*u)
        for u in np.arange(0,1,.125):points.append(d*(1-u)+e*u)
    outline=np.asarray(points)
    n=len(points);ch=min(depth*.194,b*1.31,min(span)*.062)
    frac=ch/(.5*min(span));bulge=ch*.84
    sections=[(.048,-bulge,0.),(.25,-bulge*.98,0.),(.48,-bulge*.882,.012),(.71,-bulge*.67,.014),(.836,-bulge*.423,.036)]
    sections=[q for q in sections if q[0]<1-1.73*frac]
    sections.extend([(1-1.71*frac,-bulge*.261,.068),(1-1.24*frac,-bulge*.06,.168)])
    for theta in np.linspace(0,pi/2,9):
        sections.append((1-frac*(1-sin(theta)),ch*(1-cos(theta)),.284+.666*sin(2*theta)**.79))
    sections.extend([(1,depth*.51,.038),(1,depth-ch,.122)])
    for theta in np.linspace(.16,pi/2,7):sections.append((1-frac*(1-cos(theta)),depth-ch+ch*sin(theta),.511))
    layers=[];scuff=[]
    for k,(f,h,t) in enumerate(sections):
        x,z=(outline*f).T
        yy=h+slant*mirror*x+pitch*z
        layers.append(np.stack([x,yy,z],axis=1));scuff.extend([t]*n)
    ids=np.arange((len(sections)-1)*n);follow=ids+1-(ids%n==n-1)*n
    faces=np.stack([ids,ids+n,follow+n,follow],1).tolist()
    faces.extend([list(range(n)),list(range(len(sections)*n-1,(len(sections)-1)*n-1,-1))])
    o=shape(name,np.vstack(layers).tolist(),faces,m,(center[0],y,center[1]),soft=True)
    field=o.data.attributes.new('Chafe','FLOAT','POINT');field.data.foreach_set('value',np.asarray(scuff,'f'))
    return o
def arch(p,axis,r,t,m,segments=88,profile=14,start=0.,stop=2*pi,name='Seat ring'):
    return torus(p,r,t,m,axis,segments,profile,name,start,stop)
