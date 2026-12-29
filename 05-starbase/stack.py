from pathlib import Path
import bpy, math, numpy as np, random, sys
from mathutils import Vector, Matrix, Quaternion
from math import sin,cos,pi,radians,sqrt,exp
P=Path(__file__).parent
assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='STARBASE  |  Departure'
s.unit_settings.system='NONE'
rnd=random.Random(712)
def group(name):
    global C
    C=bpy.data.collections.new(name)
    s.collection.children.link(C)
def obj(name,data):
    a=bpy.data.objects.new(name,data)
    C.objects.link(a)
    if root and a!=root:a.parent=root
    return a
root=None
def node(t,kind,x=0,y=0):
    n=t.nodes.new('ShaderNode'+kind);n.location=x,y;return n
def mathnode(t,op,a,b,x=-350,y=0):
    m=node(t,'Math',x,y);m.operation=op
    for i,v in enumerate([a,b]):
        if isinstance(v,(float,int)):m.inputs[i].default_value=v
        else:t.links.new(v,m.inputs[i])
    return m.outputs[0]
def mat(name,c,rough=.465,metal=.21):
    m=bpy.data.materials.new(name);m.use_nodes=True
    m.diffuse_color=(*c,1)
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*c,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    return m
def img(file):
    im=bpy.data.images.load(str(P/file),check_existing=True)
    if not im.packed_file:im.pack()
    return im
def skin(name,tint,r,m,tile=False):
    a=mat(name,tint,r,m);t=a.node_tree;b=t.nodes['Principled BSDF']
    tex=node(t,'TexImage',-1090,245);tex.image=img('Thermal_tiles.png' if tile else 'Rolled_steel.png')
    tex.image.colorspace_settings.name='Non-Color'
    sep=node(t,'SeparateColor',-773,200);t.links.new(tex.outputs[0],sep.inputs[0])
    v=node(t,'VectorMath',-387,265);v.operation='SCALE';v.inputs[0].default_value=tint
    f=mathnode(t,'MULTIPLY',sep.outputs[0],.94 if tile else .61,-640,450)
    t.links.new(mathnode(t,'ADD',f,.51 if tile else .661,-463,450),v.inputs['Scale'])
    t.links.new(v.outputs[0],b.inputs[0])
    t.links.new(mathnode(t,'MULTIPLY',sep.outputs[1],2*r,-389,66),b.inputs['Roughness'])
    bump=node(t,'Bump',-364,-115);bump.inputs['Distance'].default_value=.027 if tile else .014;bump.inputs['Strength'].default_value=.45
    t.links.new(sep.outputs[2],bump.inputs['Height']);t.links.new(bump.outputs[0],b.inputs['Normal'])
    return a
def emit(name,c,strength):
    a=mat(name,c);t=a.node_tree;t.nodes.clear()
    b=node(t,'Emission');b.inputs[0].default_value=(*c,1);b.inputs[1].default_value=strength
    t.links.new(b.outputs[0],node(t,'OutputMaterial',224).inputs[0])
    return a
steel=skin('01  /  Ring-rolled steel',(.481,.503,.523),.258,.91)
dull=skin('02  /  Satin band',(.388,.415,.447),.326,.883)
frost=skin('03  /  Frosted metal',(.717,.757,.786),.404,.455)
white=skin('04  /  Hoarfrost',(.82,.855,.871),.481,.221)
tiles=skin('05  /  Hexagonal charcoal ceramic',(.027,.034,.043),.548,.142,True)
tile2=skin('06  /  Weathered graphite',(.029,.034,.044),.612,.174,True)
edge=mat('Seam silver',(.433,.45,.466),.3,.755)
al=mat('Aluminum',(.574,.595,.611),.364,.67)
black=mat('Recess',(.003,.004,.006),.587,.08)
seal=mat('Graphite seal',(.022,.026,.033),.569,.28)
hot=mat('Heat tinted metal',(.181,.145,.114),.335,.746)
iron=mat('Blued iron',(.054,.073,.095),.471,.537)
paint=mat('Service blue',(.107,.144,.181),.496,.388)
dark=mat('Gunmetal',(.031,.039,.052),.427,.496)
gal=mat('Weathered zinc',(.249,.264,.28),.436,.543)
yellow=mat('Safety ochre',(.712,.329,.053),.47,.22)
rust=mat('Weathered oxide',(.326,.103,.051),.57,.31)
concrete=mat('Concrete',(.213,.22,.217),.816,.05)
tanks=mat('Pearl enamel',(.632,.655,.667),.426,.291)
soil=mat('Jetty',(.036,.049,.044),.926,.019)
grass=mat('Beach grass',(.042,.058,.028),.87,.024)
shrub=mat('Scrub',(.023,.041,.021),.92,.038)
rock=mat('Stone',(.091,.094,.089),.905,.021)
red=emit('Red warning lamps',(1.,.008,.001),15)
lamp=emit('Work lights',(1.,.666,.343),8.)
def mesh(name,v,f,m,ids=None,smooth=False,uv=None):
    me=bpy.data.meshes.new(name);me.from_pydata(np.array(v,'f').reshape(-1,3).tolist(),[],f)
    for a in (m if isinstance(m,list) else [m]):me.materials.append(a)
    if ids is not None:me.polygons.foreach_set('material_index',np.array(ids,'i').ravel())
    if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    me.update()
    if uv is not None:
        me.uv_layers.new(name='Surface').data.foreach_set('uv',np.asarray(uv,'f').ravel())
    return obj(name,me)
def shell(name,prof,m,style=None,steps=216,tile=False):
    v=[];f=[];idx=[];uv=[]
    for z,r in prof:
        for i in range(steps):
            a=2*pi*i/steps
            v.append((r*cos(a),r*sin(a),z))
    for j,((z,r),(z1,r1)) in enumerate(zip(prof,prof[1:])):
        for i in range(steps):
            a=j*steps+i;b=j*steps+(i+1)%steps
            f.append((a,b,b+steps,a+steps))
            idx.append(style((z+z1)*.5,(i+.5)*2*pi/steps,j,i) if style else 0)
            u0=i/steps*(2.15 if tile else 1.);u1=(i+1)/steps*(2.15 if tile else 1.)
            scale=.0345 if tile else .017
            uv.extend([(u0,z*scale),(u1,z*scale),(u1,z1*scale),(u0,z1*scale)])
    f.extend([list(range(steps-1,-1,-1)),list(range(len(v)-steps,len(v)))])
    idx.extend([0,0]);uv.extend([(0.,0.)]*(2*steps))
    o=mesh(name,v,f,m,idx,True,uv)
    for poly in o.data.polygons[-2:]:poly.use_smooth=False
    return o
class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.idx=[];self.mat=[];self.s=[]
    def add(self,v,f,m,sm=False):
        if m not in self.mat:self.mat.append(m)
        base=len(self.v);self.v.extend(v)
        self.f.extend(tuple(i+base for i in face) for face in f)
        self.idx.extend([self.mat.index(m)]*len(f));self.s.extend([sm]*len(f))
    def box(self,loc,size,m,angle=0,R=None):
        center=Vector(loc)
        if R is None:R=Matrix.Rotation(angle,3,'Z')
        pts=[center+R@Vector((x*size[0]/2,y*size[1]/2,z*size[2]/2)) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
        self.add(pts,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)],m)
    def beam(self,p,q,w,m,h=None):
        d=Vector(q)-Vector(p)
        self.box((Vector(p)+Vector(q))/2,(w,h or w,d.length),m,R=d.to_track_quat('Z','Y').to_matrix())
    def rod(self,p,q,r,m,n=10,r2=None):
        a,b=Vector(p),Vector(q);R=(b-a).to_track_quat('Z','Y').to_matrix()
        unit=[R@Vector((cos(2*pi*i/n),sin(2*pi*i/n),0)) for i in range(n)]
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        self.add([a+v*r for v in unit]+[b+v*(r if r2 is None else r2) for v in unit],f,m,True)
        self.add([a+v*r for v in unit]+[b+v*(r if r2 is None else r2) for v in unit],[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))],m)
    def cyl(self,x,y,z,r,h,m,n=32,r2=None):self.rod((x,y,z),(x,y,z+h),r,m,n,r2)
    def hoop(self,x,y,z,r,w,m,n=96):
        for j in range(n):
            a=(j+.5)*2*pi/n
            self.box((x+r*cos(a),y+r*sin(a),z),(w,2*r*math.tan(pi/n)*1.02,w),m,a)
    def blade(self,outline,thick,m,angle):
        n=len(outline);pts=[]
        for sign in (-1,1):
            for r,z in outline:pts.append((r*cos(angle)-sin(angle)*thick*sign*.5,r*sin(angle)+cos(angle)*thick*sign*.5,z))
        self.add(pts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))],m)
    def flush(self,name,bevel=0):
        o=mesh(name,self.v,self.f,self.mat,self.idx)
        o.data.polygons.foreach_set('use_smooth',np.array(self.s,bool))
        if bevel:
            mod=o.modifiers.new('Milled edges','BEVEL');mod.width=bevel;mod.segments=3;mod.harden_normals=True
        return o
def polar(r,a,z):return (r*cos(a),r*sin(a),z)
group('01   /   Super Heavy • frost and stainless bands')
root=obj('Launch stack | master',None);root.empty_display_size=3.
root.location=(0,0,49.)
def ringprof(start,end,count,r):
    p=[(start,r)]
    for z in np.linspace(start,end,count+1)[1:-1]:
        p.extend([(z-.041,r),(z-.009,r+.009),(z,r+.013),(z+.021,r+.005),(z+.038,r)])
    return p+[(end,r)]
def booster(z,a,j,i):
    if z<1.26:return 5
    if z<6.71:return 1
    if z>66.31:return 0
    if 41.08<z<42.38:return 1
    if 62.68<z<63.53:return 0
    if 9.66<z<40.12 or 43.32<z<61.5:return 3
    return 2
shell('Frosted barrel • welded courses',ringprof(.89,69.4,38,4.49),[steel,dull,frost,white,seal,hot],booster,288)
B=Batch()
for j in range(39):
    z=.89+(69.4-.89)*j/38
    B.hoop(0,0,z,4.497,.019 if j%6 else .04,gal if j in [0,3,22,23,35,38] else al,112)
for z,r,w,m in [(.83,4.49,.15,dark),(1.46,4.51,.146,hot),(6.67,4.48,.11,iron),(40.89,4.5,.089,seal),(41.27,4.51,.148,gal),(42.375,4.5,.064,edge),(62.82,4.501,.136,gal),(68.7,4.493,.115,iron)]:
    B.hoop(0,0,z,r,w,m,126)
for j in range(32):
    a=j*2*pi/32
    B.box(polar(4.52,a,3.814),(.102,.093,4.91),edge,a)
    if j%4==1:
        B.box(polar(4.59,a,5.74),(.209,.429,1.36),dull,a)
for a in [-2.792,-.618,.544,2.177]:
    for d,w,m in [(0,.406,gal),(.071,.311,al)]:
        B.box(polar(4.524+d,a,34.9),(.113,w,59.63),m,a)
    for z in np.arange(6.59,64,1.806):
        B.box(polar(4.634,a,z),(.069,.522,.088),iron,a)
    for z in [9.7,40.29,42.92,63.11]:
        B.box(polar(4.66,a,z),(.194,.712,.514),edge,a)
    for z in [65.75,67.01]:
        B.box(polar(4.734,a,z),(.494,.922,.98),iron,a)
for a in np.arange(0,2*pi,.09817477):
    B.rod(polar(3.058,a,-.126),polar(3.054,a,1.23),.307,hot,12,.241)
B.cyl(0,0,.13,4.33,.77,iron,96)
B.hoop(0,0,.329,4.33,.104,hot)
B.flush('Seams, ferrules and service fairings')
group('02   /   Crown lattice')
B=Batch()
for z in [69.46,69.881,71.8,72.29]:B.hoop(0,0,z,4.37,.333,edge)
for j in range(42):
    a=j*2*pi/42
    B.box(polar(4.298,a,70.811),(.279,.159,2.166),gal,a)
    B.beam(polar(4.289,a,69.976),polar(4.285,a+pi/42,71.757),.083,edge)
B.cyl(0,0,69.54,3.464,2.73,dark,96)
for a in [.379,1.949,3.521,5.092]:
    B.box(polar(4.64,a,66.78),(.88,1.219,2.11),iron,a)
    for side in [-1,1]:
        u=Vector(polar(4.84,a,67.43))+Vector((-sin(a),cos(a),0))*side*1.645
        v=Vector(polar(7.78,a,67.25))+Vector((-sin(a),cos(a),0))*side*1.298
        B.beam(u,v,.243,dark,.867)
    for j in range(12):
        f=j/11;d=4.84+2.94*f
        B.box(polar(d,a,67.43-.18*f),(.119,3.43-.79*f,.847),iron if j%11 else dark,a)
    for j in range(13):
        v1=Vector(polar(4.84,a,67.43))+Vector((-sin(a),cos(a),0))*(j/12-.5)*3.3
        v2=Vector(polar(7.78,a,67.25))+Vector((-sin(a),cos(a),0))*(j/12-.5)*2.61
        B.beam(v1,v2,.083,seal,.869)
    B.rod(polar(4.28,a,65.02),polar(5.756,a,67.07),.219,gal)
B.flush('Four grated silhouettes and open truss')
group('03   /   Starship • nose and tiled faces')
prof=ringprof(72.35,105.41,18,4.51)
from math import atan2
for h in np.linspace(.01,17.12,114):
    u=h/17.15
    r=4.51*(1-u*u)**.693
    prof.append((105.41+h,max(.016,r)))
prof.append((122.56,.032))
def tilemask(z,a,j,i):
    angle=atan2(sin(a+2.297),cos(a+2.297))
    fraction=1.533+.035*sin(z*.523)+.227*max(0,(z-111.)/11.)
    if z>121.91:return 1
    if abs(angle)<fraction:
        if z<74.18 or abs(angle)>fraction-.072 or 96.12<z<96.39:return 1
        return 0
    if z<76.631 or 99.03<z<101.4:return 3
    return 2
shell('Starship | silver and obsidian',prof,[tiles,tile2,steel,dull],tilemask,352,True)
B=Batch()
for z in np.linspace(72.35,105.41,19):
    for a in np.linspace(-.713,2.369,61):
        B.box(polar(4.528,a,z),(.025,.257,.022),edge,a)
for a in [-.717,2.407]:
    B.box(polar(4.525,a,88.83),(.081,.192,32.94),dark,a)
    B.box(polar(4.573,a+.019,89.1),(.072,.079,32.16),gal,a)
    for z in np.arange(74,105,1.834):B.box(polar(4.58,a,z),(.082,.24,.049),seal,a)
for i in range(42):
    a=-3.799+i*.071
    B.box(polar(4.512,a,73.43),(.041,.174,.079),iron,a)
B.flush('Tile margin and steel joints')
for side,a in enumerate([-.373,pi+.294]):
    for k,(title,shape,T) in enumerate([
        ('Aft',[(3.924,72.52),(8.66,72.52),(8.49,77.9),(5.36,86.044),(4.096,87.761)],.553),
        ('Forward',[(3.306,109.531),(6.374,109.551),(5.48,113.7),(2.232,119.11),(1.621,119.68)],.381)]):
        part=Batch()
        part.blade(shape,T,seal if side else iron,a)
        V=np.array(shape);center=V.mean(0)
        part.blade(center+(V-center)*[.916,.941],T+.051,tiles if side else dull,a)
        for j in range(len(V)):
            start=V[j];end=V[(j+1)%len(V)]
            part.rod(polar(*[start[0],a,start[1]]),polar(end[0],a,end[1]),.116,iron,12)
        edgeV=V[[0,-1]]
        part.rod(polar(edgeV[0,0]+.336,a,edgeV[0,1]),polar(edgeV[1,0]+.362,a,edgeV[1,1]),.364 if not k else .273,gal,24)
        part.flush(title+' flap | '+str(side+1),.036)
root=None
