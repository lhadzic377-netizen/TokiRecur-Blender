import bpy, bmesh, ast, numpy as np
from pathlib import Path
from math import pi, exp, cos, sin
from mathutils import Matrix, Vector
D=Path(__file__).parent
assert bpy.app.background and bpy.data.filepath==str(D/'ReferenceFleet.blend')
scene=bpy.context.scene
collection=next(c for c in scene.collection.children if c.name.startswith('02  |'))
parent=next(o for o in collection.objects if o.type=='EMPTY')
prefix='02'
ink=bpy.data.materials['Fine graphite seams']
tree=ast.parse((D/'fleet.py').read_text())
tree.body=[fn for fn in tree.body if isinstance(fn,ast.FunctionDef) and fn.name in ('finish','link','mesh','solid','pipe','seq','interp')]
exec(compile(tree,'fleet.py','exec'))
# Solve the orthographic view from the nose and the two tip anchors.
M=np.array([[582.5/14,-293.5/18.27],[-72/14,-272./18.27]])
ev,vec=np.linalg.eigh(M@M.T)
P=np.column_stack([M,vec[:,0]*np.sqrt(ev[1]-ev[0])])
if P[1,2]>0:P[:,2]*=-1
O=np.array([77.,354.])
def project(v):return np.asarray(v)@P.T+O
def bounds(obj):
    points=np.empty(3*len(obj.data.vertices),'f');obj.data.vertices.foreach_get('co',points)
    return project(points.reshape(-1,3))
prior=bounds(next(o for o in collection.objects if 'Continuous folded' in o.name))
bpy.data.batch_remove([o for o in collection.objects if o!=parent])
parent['Asset type']='Static exterior study | matched three-quarter view'
blue=finish('Cirrus | glacier blue',(.218,.279,.391),.476,.246,True)
trim=finish('Cirrus | mist perimeter',(.349,.418,.536),.499,.23,True)
tape=finish('Cirrus | pale fillets',(.434,.504,.61),.436,.34)
panel=finish('Cirrus | muted steel',(.161,.209,.302),.51,.286,True)
dark=finish('Cirrus | charcoal inset',(.017,.021,.03),.389,.39)
bronze=finish('Cirrus | bronze front pane',(.064,.036,.029),.097,.659)
sideglass=finish('Cirrus | smoked return',(.023,.017,.032),.124,.716)
haze=finish('Cirrus | muted pearl',(.259,.319,.427),.48,.26)
line=finish('Cirrus | blue graphite',(.105,.144,.207),.562,.236)
pewter=finish('Cirrus | dark pewter',(.073,.089,.11),.396,.456)
charcoal=finish('Cirrus | soft recess',(.038,.044,.06),.45,.25)
rim=finish('Cirrus | reflected brass',(.414,.313,.208),.23,.56)
under=finish('Cirrus | shaded underside',(.145,.185,.261),.59,.201,True)
# Contour weights describe a symmetric piece of artwork in the original collection's local units.
shape=np.array([
 [0,0.,14.028,0.,.437],[1.72,1.062,14.189,.023,.452],[3.01,1.864,14.423,.035,.488],
 [3.57,2.214,14.443,.041,.478],[3.63,2.263,14.432,.042,.477],[3.72,2.412,14.407,.044,.469],
 [4.74,4.31,14.316,.071,.436],[6.233,7.096,14.139,.145,.353],
 [6.58,7.745,14.078,.178,.333],[6.786,8.081,14.04,.193,.321],
 [6.967,8.317,14.009,.201,.312],[7.146,8.472,13.975,.207,.301],
 [7.357,8.594,13.94,.212,.291],[7.66,8.74,13.886,.209,.279],
 [9.27,9.50,13.728,.191,.221],[10.746,10.195,13.587,.172,.171],
 [15.732,12.55,14.127,.064,.061],[16.226,12.784,14.149,.052,.053],
 [17.43,13.352,14.064,.022,.024],[18.245,13.988,14.007,.001,.002],
 [18.27,14.,14.003,0.,0.]])
def edges(y):
    r=abs(np.asarray(y,float))
    return [np.interp(r,shape[:,0],shape[:,j]) for j in range(1,5)]
def ramp(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)
def fair(x,table):
    x=np.asarray(x)
    return interp(np.clip(x.ravel(),table[0][0],table[-1][0]),table)[:,0].reshape(x.shape)
def skin(x,y,top=True):
    x,y=np.broadcast_arrays(np.asarray(x,dtype=float),np.asarray(y,dtype=float))
    r=abs(y)
    f,b,lf,lb=edges(y)
    t=np.clip((x-f)/(b-f),0.,1.)
    # The center crown is a function of absolute chord position, not distance from a kinked edge.
    foot=lf*(1-ramp(t))+lb*ramp(t)
    cushion=(.101+.257*np.exp(-(r/7.)**2))*(1.28-.65*t)*np.sin(pi*t)**.67
    cushion*=np.minimum(1.,(b-f)*.42)
    taper=ramp((x-f)/1.478)*ramp((b-x)/1.896)
    center=1.219*np.exp(-((x-7.35)/5.29)**2-(r/4.26)**2)*taper
    shoulders=.436*np.exp(-((x-10.84)/2.81)**2-((r-3.62)/1.907)**2)*taper
    if not top:
        return foot-.71*cushion-.658*center-.71*shoulders-.24*np.exp(-((x-8.77)/2.18)**2-(r/2.73)**2)*taper
    width=fair(x,[(1.05,.446),(2.89,.94),(3.135,1.059),(3.38,1.3),(4.66,1.39),(5.42,1.39),(5.968,1.36),(6.26,1.31),(6.47,1.3),(8.94,2.11)])
    peak=fair(x,[(0.,0.),(1.21,.381),(2.11,.746),(2.89,1.293),(3.135,1.42),(3.38,1.518),(4.66,1.729),(5.42,1.754),(5.968,1.689),(6.26,1.617),(6.47,1.51),(7.17,1.437),(8.74,1.421),(10.61,1.21)])
    sill=fair(x,[(0,0),(1.21,.31),(2.24,.556),(2.89,.697),(3.38,.676),(4.66,.746),(5.42,.765),(5.968,.832),(6.26,.944),(6.47,1.02),(7.17,1.233),(8.74,1.421),(10.61,1.21)])
    cabin=sill+(peak-sill)*np.exp(-2.48*(r/width)**2.48)
    body=foot+cushion+center*(.419+.581*ramp((x-4.9)/4.57))+shoulders
    weight=(1-ramp((r-1.47)/1.84))*ramp((x-f)/1.484)*(1-ramp((x-7.11)/3.01))
    return body+(cabin-body)*weight
def xyz(x,y,lift=0,top=True):
    x,y=np.broadcast_arrays(x,y)
    return np.stack((x,y,skin(x,y,top)+lift),axis=-1)
def chord(a,t,lift=0,top=True):
    f,b,*_=edges(a)
    return xyz(f+(b-f)*t,a,lift,top)
ys=np.unique(np.r_[np.linspace(-18.27,18.27,797),shape[:,0],-shape[:,0]])
ys=ys[np.r_[True,np.diff(ys)>.0001]]
angles=np.arange(448)*2*pi/448
t=.5-.5*np.cos(angles)
rows=chord(ys[:,None],t)
rows[:,225:]=chord(ys[:,None],t[225:],top=False)
ids=np.zeros(rows.shape[:2],dtype='i')
ids[:,224:]=3
ids[:,(t<.013)|(t>.966)]=1
ids[(np.abs(ys)[:,None]>7.74)&(t>.75)&(t<.936)]=2
ids[abs(ys)>17.62]=1
wing=solid('Continuous shell | crown to tips',rows,[blue,trim,haze,under],ids[:-1])
# All the ornamental inlays are sampled on, and slightly sunk into, the finished surface.
def stroke(name,path,radius,material,loop=False):
    p=np.asarray(path)
    if loop and np.linalg.norm(p[-1]-p[0])<1e-5:p=p[:-1]
    pipe(name,p,radius,material,loop)
def polyline(name,coords,mat,radius=.009,closed=True,offset=.009,top=True):
    points=np.asarray(coords)
    if closed:points=np.vstack([points,points[0]])
    pts=[]
    for a,b in zip(points,points[1:]):
        count=max(5,int(np.linalg.norm(b-a)*26))
        pts.extend(np.linspace(a,b,count,endpoint=False))
    if not closed:pts.append(points[-1])
    x,y=np.array(pts).T
    stroke(name,xyz(x,y,offset,top),radius,mat,closed)
def plaque(name,outline,mat,outline_mat=None,offset=.014,top=True):
    pts=np.asarray(outline,float)
    center=pts.mean(axis=0)
    points=[]
    for a,b in zip(pts,np.roll(pts,-1,axis=0)):
        count=max(3,int(np.linalg.norm(b-a)*25))
        points.extend(np.linspace(a,b,count,endpoint=False))
    perimeter=np.array(points)
    # Radial tessellation keeps long, narrow plates from bridging a curved surface.
    radii=np.r_[np.linspace(.032,1.,13),np.linspace(.996,.032,13)]
    lifts=np.r_[np.full(13,offset),np.full(13,-.036 if top else .036)]
    q=center+(perimeter[None,:,:]-center)*radii[:,None,None]
    v=xyz(q[:,:,0],q[:,:,1],lifts[:,None],top)
    solid(name,v,mat)
    if outline_mat is not None:polyline(name+' | edge',outline,outline_mat,.009,True,offset+.005,top)
def hatch(x,y,w,h,c=.1):
    a=w*.5;b=h*.5;d=min(a*.55,b*.55,c)
    return np.array([(-a,-b+d),(-a+d,-b),(a-d,-b),(a,-b+d),(a,b-d),(a-d,b),(-a+d,b),(-a,b-d)])+[x,y]
def hy(x):
    return fair(x,[(2.898,.022),(3.147,.759),(3.38,1.36),(4.66,1.47),(5.42,1.39),(5.968,1.1),(6.26,.66),(6.47,.02)])
def pane(sign,x0,x1,q0,q1,mat):
    u=np.linspace(x0,x1,103)[:,None]
    width=np.linspace(q0,q1,41)
    y=hy(u)*width*sign
    # Cross-sections run down the glass, across the buried return and up the center seam.
    Y=np.concatenate([y,y[:,::-1]],axis=1)
    z=np.r_[np.full(41,.022),np.full(41,-.033)]
    v=xyz(u,Y,z)
    solid('Flush glazing',v,mat)
    return v[:,:41]
for sign in [-1,1]:
    v=pane(sign,2.898,4.715,.002,1.,bronze)
    w=pane(sign,4.715,6.47,.002,1.,sideglass)
    for a in (v,w):
        stroke('Bond line',a[:,-1],.019,dark)
        stroke('Gasket',a[:,-1]+[0,0,.014],.008,haze)
    stroke('Glass division',v[-1],.011,sideglass)
    stroke('Forward bevel',v[:25,-1]+[0,0,.026],.014,tape)
    stroke('Glazing facet',v[2:91,12]+[0,0,.006],.007,rim)
    polyline('Brow seam',[(2.022,sign*.108),(2.196,sign*.613),(2.776,sign*.891)],haze,.014,False)
    plaque('Small fairing',np.array([[2.241,.488],[2.477,.16],[2.787,.212],[2.593,.679]])*[1,sign],haze)
    for y,wid,c in [(.899,.034,tape),(1.092,.043,haze)]:
        stroke('Window return',xyz(seq(6.621,7.034,30),sign*y,.003),wid*.33,c)
    # Slim continuous leading-edge border and angular control breaks.
    for u in (.019,.038):
        y=seq(.076,17.872,475)*sign
        f,b,*_=edges(y)
        stroke('Leading bevel',xyz(f+np.minimum(.118 if u<.03 else .227,(b-f)*u*3.21),y,.006),.012 if u<.03 else .008,tape if u<.03 else haze)
    for u in (.748,.93):
        y=seq(6.67,17.28,339)*sign
        stroke('Rear strip',chord(y,u,.005),.011,trim if u<.8 else line)
    for a,b in [(7.91,10.73),(10.754,13.61),(13.634,16.013)]:
        y=seq(a,b,75)*sign
        stroke('Segment edging',chord(y,.793,.006),.013,tape)
        for r in (a,b):stroke('End joint',chord(sign*r,seq(.748,.982,39),.004),.008,line)
    y=seq(10.82,16.176,124)*sign
    outline=np.vstack([chord(y,.121,.009),chord(y[::-1],.233,.009)])
    stroke('Border inlay',outline,.019,tape,True)
    for val in (.43,.562):
        y=seq(12.62,16.324,136)*sign
        stroke('Outboard line',chord(y,val,.008),.012,trim)
    stroke('Tip break',chord(16.226*sign,seq(.01,.965,63),.01),.016,line)
    stroke('Tip edging',chord(16.336*sign,seq(.01,.966,63),.011),.013,tape)
    for val in (8.29,10.746):
        stroke('Mid panel edge',chord(sign*val,seq(.032,.969,74),.005),.008,trim)
    plaque('Aft shadow',np.array([[13.49,2.488],[13.39,4.21],[13.67,4.873],[14.248,4.877],[14.39,3.19],[14.323,2.532]])*[1,sign],dark,line,.012)
    plaque('Trailing surround',np.array([[12.71,3.039],[13.45,3.139],[13.322,4.279],[12.913,3.898]])*[1,sign],haze,trim)
    for x,y,w,h in [(9.758,1.194,1.224,.748),(11.809,.986,1.187,.464),(7.226,3.591,.536,.729),(6.088,3.017,.373,.588),(10.872,3.717,.347,.571)]:
        plaque('Conformal plate',hatch(x,y*sign,w,h,.103),panel if x<7 else blue,trim)
    for xx,yy,w,h in [(6.027,3.39,.43,.396),(10.986,4.637,.41,.231),(11.322,5.376,.188,.407),(11.454,5.956,.216,.389),(12.657,6.639,.331,.218)]:
        plaque('Graphite inset',hatch(xx,yy*sign,w,h,.065),pewter if xx<11 else line,haze)
    for liney in (2.047,2.149,2.247):
        polyline('Upper tick',[(5.071,sign*liney),(5.383,sign*(liney+.041))],trim,.012,False)
    for x,y,w,h in [(4.091,2.348,.213,.246),(5.031,3.351,.361,.151),(8.552,5.059,.356,.201),(11.028,7.548,.466,.231),(12.177,8.677,.479,.198)]:
        plaque('Satin stencil',hatch(x,y*sign,w,h,.071),tape)
    for col in [0,1]:
        for j in range(5):
            plaque('Small marking',hatch(8.092+.044*col,(.067+.104*j)*sign,.112,.059,.008),tape)
    polyline('Rear seam',[(11.491,sign*1.707),(12.302,sign*1.715),(12.521,sign*1.985),(13.457,sign*2.13)],trim,.01,False)
    polyline('Keel seam',[(5.435,.72*sign),(6.186,.919*sign),(9.312,.918*sign),(9.994,.551*sign)],line,.013,False,-.007,False)
    # A shallow lower lip just visible below the chine in the supplied view.
    block=np.array([[6.151,2.281],[6.383,3.914],[8.643,4.113],[9.674,2.891],[8.31,2.245]])*[1,sign]
    bot=block.mean(0)+.781*(block-block.mean(0))
    v=np.stack([xyz(block[:,0],block[:,1],.19,False),xyz(bot[:,0],bot[:,1],-.388,False)])
    solid('Lower lip',v,[under,pewter],np.array([[1,0,0,0,0]]),False)
stroke('Flush center trim',xyz(seq(2.898,6.47,175),0.,.022),.008,bronze)
for a,b in [(8.422,9.727),(10.885,11.854)]:
    for side in [-1,1]:
        path=np.array([[a,.073],[a+.089,.798],[b,.782],[b-.032,.054]])*[1,side]
        plaque('Spine panel',path,panel,trim)
        polyline('Inner accent',[(a+.046,side*.051),(b-.137,side*.058)],haze,.017,False,.022)
for s in [-1,1]:
    polyline('Chevron',[(10.36,s*.666),(9.883,s*.006)],dark,.036,False,.032)
# A consistent outside winding also makes the assets usable in solid viewport mode.
for obj in collection.objects:
    if obj.type!='MESH':continue
    bm=bmesh.new();bm.from_mesh(obj.data)
    if bm.calc_volume(signed=True)<0:
        bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data)
    bm.free();obj.data.update()
bpy.context.view_layer.update()
basis=np.eye(3);basis[:2]=P*np.array([[1],[-1]])/np.sqrt(ev[1])
basis[2]=np.cross(*basis[:2])
quat=Matrix(basis.T).to_quaternion()
def frame(offset):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                v=area.spaces.active
                v.overlay.show_overlays=False;v.shading.type='SOLID';v.shading.light='STUDIO';v.shading.color_type='MATERIAL'
                v.shading.show_cavity=True;v.shading.cavity_type='BOTH'
                v.region_3d.view_perspective='ORTHO'
                v.region_3d.view_rotation=quat
                v.region_3d.view_location=Vector((10.438,.0,.276))+offset
                v.region_3d.view_distance=17.8
for o in scene.objects:o.select_set(False)
parent.select_set(True);bpy.context.view_layer.objects.active=parent
def measure(a):
    landmarks=np.array([[77,354],[118,286],[321,196],[356,24],[366,10],[409,38],[470,114],[589,184],[661,262],[758,336],[815,435],[929,520],[953,554],[913,539],[535,406],[223,395]])
    hull=np.vstack([a[:,:2]]) if a.ndim==2 else a
    misses=[np.linalg.norm(hull-p,axis=1).min() for p in landmarks]
    return np.array(misses)
before=measure(prior)
now=measure(project(np.concatenate([rows[:,0],rows[:,224]])))
print('Original nearest surface vertex',np.round(before,1))
print('New outline offsets',np.round(now,1))
print('Window corners',project(xyz(np.array([2.83,3.4,4.715,5.898,6.523]),-hy(np.array([2.83,3.4,4.715,5.898,6.523])),.022)).round(1))
print('Assets',len(collection.objects),'mesh faces',sum(len(o.data.polygons) for o in collection.objects if o.type=='MESH'))
frame(parent.location)
def save(name):
    dest=D/name
    if dest.exists():
        assert dest.name in ('ReferenceFleet-Cirrus.blend','Cirrus.blend') and dest.stat().st_mtime<Path(__file__).stat().st_mtime
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
save('ReferenceFleet-Cirrus.blend')
for c in list(scene.collection.children):
    if c!=collection:
        bpy.data.batch_remove(list(c.objects))
        bpy.data.collections.remove(c)
parent.location=(0,0,0);scene.name='Cirrus | Reference 02'
frame(parent.location);bpy.context.view_layer.update()
save('Cirrus.blend')
