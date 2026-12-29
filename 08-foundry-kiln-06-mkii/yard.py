yard=collection('BREAKERS   /   yard')
static('01  |  Casting floor',yard)
pavement=worn('Pavement • wet patches',(.131,.12,.099),.14,.61,.5,.093,True)
box((0,0,-.146),(290,280,.286),pavement,0,name='Reclamation apron')
sand=flat('Dust',(.182,.142,.102),.9,.039)
brown=flat('Cinder',(.049,.046,.042),.849,.094)
concrete=flat('Concrete',(.233,.203,.176),.75,.12)
mud=flat('Patina',(.099,.079,.065),.872,.087)
for i in range(-4,5):
    box((i*5.81-1.57,0,-.006),(.018,68.,.011),brown,0)
    box((0,i*5.81+2.17,-.006),(74.,.019,.013),brown,0)
for x in [-5.07,4.569]:
    for i in range(36):
        box((x,i*.691-8,.001),(.125,.68,.005),gold,0)
def debris():
    verts=[];faces=[];ids=[]
    for k in range(28421):
        x=rng.uniform(-12,14);y=rng.uniform(-10,19)
        if abs(x)<3 and y<1.71 and rng.random()<.627:continue
        r=.004+.073*rng.random()**5
        if abs(x)>4.6:r*=2.19
        if y<-2.66:r*=.74
        a=rng.random()*2*pi;offset=len(verts)
        for j in range(5):
            phi=a+j*2*pi/5
            verts.append((x+r*cos(phi)*rng.uniform(.64,1.4),y+r*sin(phi),-.004))
        verts.append((x+.17*r,y,.04*r+r*rng.uniform(.095,.951)))
        for i in range(5):faces.append((offset+i,offset+(i+1)%5,offset+5));ids.append(k%4)
    me=bpy.data.meshes.new('Aggregate')
    me.from_pydata(verts,[],faces)
    for m in (sand,brown,concrete,mud):me.materials.append(m)
    me.polygons.foreach_set('material_index',np.array(ids,'i'));me.update()
    put('Loose shale & slag',me)
debris()
static('02  |  Container stacks',yard)
teal=flat('Salt blue',(.037,.095,.144),.512,.241)
brick=flat('Primer red',(.269,.061,.029),.566,.208)
ochre=flat('Yellow oxide',(.49,.205,.051),.53,.253)
pale=flat('Freight white',(.422,.41,.369),.491,.284)
class Block:
    def __init__(self):self.v=[];self.f=[];self.ids=[];self.m=[]
    def add(self,x,y,z,l,w,h,m):
        if m not in self.m:self.m.append(m)
        i=len(self.v)
        self.v.extend([(x+a*l/2,y+b*w/2,z+c*h/2) for c in (-1,1) for b in (-1,1) for a in (-1,1)])
        for f in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]:self.f.append(tuple(i+k for k in f));self.ids.append(self.m.index(m))
    def flush(self,name):
        obj=shape(name,self.v,self.f,self.m[0])
        for m in self.m[1:]:obj.data.materials.append(m)
        obj.data.polygons.foreach_set('material_index',np.array(self.ids,'i'))
def container(x,y,k,m,length=11.7):
    z=1.31+k*2.632
    A=Block();add=A.add
    add(x,y,z,length,2.297,2.492,m)
    for s in [-1,1]:
        for t in [-1,1]:
            add(x+length*s/2,y+1.161*t,z,.113,.127,2.592,m)
            add(x,y+s*1.154,z+1.221*t,length,.136,.131,m)
            add(x+s*length/2,y,z+t*1.216,.184,2.352,.133,m)
            for sign in [-1,1]:add(x+length*s/2,y+1.164*t,z+sign*1.227,.191,.18,.142,iron)
        for i in range(int(length/.266)):
            add(x-length*.5+.193+.265*i,y+1.164*s,z,.128,.082,2.316,m)
        for w in (-.826,-.314,.314,.826):
            add(x+(length/2+.069)*s,y+w,z,.049,.051,2.257,grey)
            for a in [-.996,0,.996]:add(x+(length/2+.087)*s,y+w,z+a,.061,.133,.066,iron)
    A.flush('Shipping container')
    if k and x<0:
        marking((x+1.44,y-1.231,z+.141),rng.choice(['F   /   7 4','B A Y   2 1','W H   0 5']),.37,pale)
        marking((x+1.44,y-1.231,z-.162),'NORTH  BASIN',.116,stencil)
for x,y,count,l in [(-12,7.437,3,11.7),(-3.77,14.6,2,11.7),(-10,17.31,3,11.7),(9.61,10.28,2,11.7),(11.79,14.15,3,11.7),(8.871,3.47,2,6.13),(-8.762,3.4,2,6.12),(15.1,-.11,3,11.7),(-19,10,4,11.7)]:
    for k in range(count):container(x+.149*(k%2),y,k,rng.choice([brick,teal,brick,pale,teal,ochre]),l)
static('03  |  Industrial silhouette',yard)
for x in (-31,1.5,19):
    for d in [-1,1]:
        y=28
        beamseg((x+d*3.14,y,0),(x+d*.971,y,10.047),.37,.56,iron,0)
        beamseg((x+d*.971,y,10.047),(x+d*.642,y,14.263),.37,.48,iron,0)
        for j in range(4):
            beamseg((x+d*(3.11-j*.546),y,2.51*j),(x-d*(2.543-j*.546),y,2.51*(j+1)),.132,.134,iron,0)
    box((x,28,10.13),(5.95,3.66,.674),iron,0)
    box((x,28,11.319),(3.51,2.354,1.636),ox,0)
    for j in [0,1]:
        beamseg((x-5.5,28,11.74+j*1.016),(x+10.53,28,15.796+j*1.016),.16,.221,iron,0)
        rod((x+9.6+j*.3,28,15.4),(x+9.6+j*.3,28,8.6),.035,black,6,0)
    for j in range(18):
        a=x-5.5+.887*j;h=11.74+.226*j
        beamseg((a,28,h+(j%2)*1.016),(a+.887,28,h+.226+(1-j%2)*1.016),.081,.118,iron,0)
    for j in [-1,1]:rod((x-1,28,17.71),(x+4+7.31*j,28,14.932+j*1.851),.038,black,6,0)
for j in range(15):
    x=-19+j*2.4
    box((x,19,1.19),(.069,.069,2.38),iron,0)
    for z in [1.,2.22]:box((x,19,z),(2.43,.048,.054),iron,0)
for i in [-1,1]:
    for j in range(6):
        x=i*rng.uniform(4.98,7.99);y=rng.uniform(-.17,6.14)
        r=rng.uniform(.367,.904)
        for k in range(6):torus((x+.031*k,y+.103*k,r),r,.064,black if k%3 else iron,front,36,6,'Coiled hose')
    for j in range(12):
        x=i*rng.uniform(4,9);y=rng.uniform(-1.965,5.674)
        rod((x,y,.193),(x+1.61,y+.587,.211),.174,rng.choice([ox,iron,grey]),18,.019)
    for j in range(9):
        x=i*rng.uniform(2.79,6.292)
        hose([(x,-3,.062),(x+.743,-.66,.067),(x-.581,1.31,.071),(x+1.137,3.855,.074),(x+2,6.,.087)],rng.uniform(.024,.065),rub)
static('04b  |  Reclamation alley',yard)
# These out-of-focus layers give the robot a scale cue and break up the bare skyline.
for s in [-1,1]:
    x=-4.13 if s<0 else 5.77
    y=12 if s<0 else 13.59
    for dx in [-.27,.27]:
        rod((x+dx,y,0),(x+dx,y,8.42),.061,iron,10,.004)
    for k in range(14):
        z=.06+.592*k
        beamseg((x-.27,y,z),(x+.27,y,z+.58),.04,.04,iron,.004)
        beamseg((x+.27,y,z),(x-.27,y,z+.58),.04,.04,iron,.004)
    for i in range(5):
        for j in range(2):
            box((x-.91+i*.438,y,8.5+j*.483),(.413,.278,.439),black,.031)
            box((x-.91+i*.438,y-.148,8.5+j*.483),(.317,.018,.321),beam,.01)
for x in [-21,-11.77,1.3,7.6,9.01,14.6]:
    rod((x,26,0),(x,26,9.4),.081,iron,12,.008)
    box((x,26,9.33),(1.39,.2,.151),grey,.021)
    hose([(x-7,26,9.31),(x-3.27,26,8.36),(x,26,9.31)],.021,black)
for j in range(7):
    x=-10+j*1.736
    y=26.5+rng.uniform(-1,1)
    h=rng.uniform(5.1,9.82)
    rod((x,y,.03),(x,y,h),.763,grey,20,.03)
    torus((x,y,h-.326),.77,.038,iron,up,36)
    disc((x,y,h),.821,.161,black,up)
for s in [-1,1]:
    for i in range(32):
        x=s*rng.uniform(4.53,6.97);y=rng.uniform(-3.5,4.8)
        box((x,y,.165+rng.random()*.191),(rng.uniform(.167,.429),rng.uniform(.701,1.49),.128),rng.choice([ox,iron,black,grey]),.026,(.51*rng.random(),.39*rng.random(),rng.uniform(0,pi)),'Reclaimed stock')
for k in range(4):
    x=-1.563+k*.313
    hose([(x-2.28,-4.371,.017),(x-1.98,-2.769,.034),(x-2.911,-1.159,.06),(x-2.853,2.443,.044),(x-3.224,4.55,.052)],.049,rub)
for j in range(2):
    a=V((-3.42+1.31*j,-3.6-1.2*j,.023))
    for k in range(29):
        loc=a+V((.183*k,.12*sin(k*.37+.7*j),.081*(k%2)))
        arch(loc,V((0,1,0)) if k%2 else up,.087,.02,iron if k%3 else grey,36,8,name='Tow chain').scale.x=1.65
for j in range(8):
    x=rng.choice([-1,1])*rng.uniform(2.87,3.911);y=rng.uniform(-2.42,4.1)
    disc((x,y,.041),.142,.063,black,up,6,.005)
    socket((x,y,.071),up,.082,grey)
static('04  |  Atmosphere',yard)
fog=bpy.data.materials.new('Warm harbor air');fog.use_nodes=True
t=fog.node_tree;t.nodes.clear()
v=addnode(t,'VolumePrincipled',-220,0)
v.inputs['Density'].default_value=.035;v.inputs['Anisotropy'].default_value=.562
v.inputs['Color'].default_value=(.81,.761,.69,1)
t.links.new(v.outputs[0],addnode(t,'OutputMaterial',126,0).inputs['Volume'])
box((0,16,8),(92,30,20),fog,0,name='Background dust').display_type='WIRE'
for j in range(46):
    x=rng.uniform(-7,7);y=rng.uniform(.46,10);z=rng.uniform(.32,7.456);r=rng.uniform(.004,.013)
    disc((x,y,z),r,.005,beam if j%4==0 else copper,front,6,0,'Dust mote')
static('05  |  Portrait cameras and light',yard)
def target(o,p):
    o.rotation_euler=(V(p)-o.location).to_track_quat('-Z','Y').to_euler()
def camera(name,loc,look,lens,focus,fstop):
    a=bpy.data.cameras.new(name);o=put(name,a,loc);target(o,look)
    a.lens=lens;a.sensor_fit='VERTICAL';a.sensor_height=36.
    a.dof.use_dof=True;a.dof.focus_distance=(V(loc)-V(focus)).length;a.dof.aperture_fstop=fstop
    a.dof.aperture_blades=8
    return o
S.camera=camera('01 • Yard portrait',(8.51,-20.97,1.647),(-.142,0,4.157),74.21,(.1,-.546,5.641),1.12)
camera('02 • Operator',(3.716,-10.852,6.76),(.031,-.26,7.288),99,(0,-.827,7.89),2.28)
def lamp(name,typ,loc,look,power,color,w,h=None):
    data=bpy.data.lights.new(name,typ)
    o=put(name,data,loc);target(o,look);data.energy=power;data.color=color
    if typ=='AREA':
        data.shape='RECTANGLE';data.size=w;data.size_y=h or w
    if typ=='SUN':data.angle=radians(w)
    if typ=='POINT':data.shadow_soft_size=w
    return o
lamp('Late sun','SUN',(4.28,10.8,6.18),(0,0,0),10.52,(1.,.683,.408),1.66)
lamp('Apron bounce','AREA',(-6,-7,9),(0,0,5),698,(.683,.843,1),6,8)
lamp('Gantry rim','AREA',(4.8,3.4,10),(0,0,6),2114,(1.,.603,.322),3,5)
lamp('Narrow reflection','AREA',(7,-4.7,4.4),(0,0,5),421,(.716,.842,1.),1.61,6.8)
lamp('Overcast kick','AREA',(-3,-5,2.5),(0,-.1,3.6),206,(.8,.896,1.),4,3)
lamp('Shop spill','AREA',(-4.72,1.83,5.12),(-1.,0,3.),429,(1.,.452,.182),2.8,3.6)
lamp('Crown strip','AREA',(-3.7,1.51,12.91),(0,0,6.71),1342,(.682,.841,1.),8,1.2)
lamp('Cab bounce','POINT',(0,-1.67,6.186),(0,0,0),4.81,(.009,.611,1.),.284)
lamp('Optic scatter','POINT',(.087,-1.103,7.858),(0,0,0),1.88,(.017,.736,1.),.126)
S.world=bpy.data.worlds.new('Gulf salvage • salt air');S.world.use_nodes=True
t=S.world.node_tree;t.nodes.clear();ln=t.links.new
sky=addnode(t,'TexEnvironment',-815,15)
sky.image=img('/home/lukehadzic/polyhaven/farmland_overcast_4k.hdr')
env=addnode(t,'Background',-314,29);env.inputs[1].default_value=.228
ln(sky.outputs[0],env.inputs[0])
mix=addnode(t,'MixShader',98,43);ray=addnode(t,'LightPath',-248,558)
ln(ray.outputs[0],mix.inputs[0]);ln(env.outputs[0],mix.inputs[1])
vis=addnode(t,'Background',-257,-297);vis.inputs[1].default_value=1.43
clouds=addnode(t,'TexEnvironment',-689,-321)
clouds.image=img('/home/lukehadzic/LightningStudio/Starbase/Gulf_dawn.hdr')
ln(clouds.outputs[0],vis.inputs[0]);ln(vis.outputs[0],mix.inputs[2])
ln(mix.outputs[0],addnode(t,'OutputWorld',328,0).inputs[0])
S.render.engine='CYCLES';S.cycles.samples=128;S.cycles.use_denoising=True
S.cycles.use_adaptive_sampling=True;S.cycles.adaptive_threshold=.014;S.cycles.adaptive_min_samples=10
S.cycles.max_bounces=7;S.cycles.diffuse_bounces=3;S.cycles.glossy_bounces=4
S.cycles.volume_bounces=0;S.cycles.sample_clamp_indirect=6.1
S.render.resolution_x=3276;S.render.resolution_y=4096;S.render.resolution_percentage=100
S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGB';S.render.image_settings.color_depth='16'
S.render.filepath='//Kiln-06-II.png'
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - High Contrast';S.view_settings.exposure=-.52
tree=bpy.data.node_groups.new('Glass | halation','CompositorNodeTree');S.compositing_node_group=tree
tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
layers=tree.nodes.new('CompositorNodeRLayers');layers.location=(-363,0)
g=tree.nodes.new('CompositorNodeGlare');g.inputs['Type'].default_value='Fog Glow';g.inputs['Threshold'].default_value=2.3
g.inputs['Strength'].default_value=.149;g.inputs['Size'].default_value=.335
output=tree.nodes.new('NodeGroupOutput');output.location=(285,0)
tree.links.new(layers.outputs[0],g.inputs['Image']);tree.links.new(g.outputs['Image'],output.inputs['Image'])
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=2.75
            sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True;sp.shading.cavity_type='BOTH'
            sp.overlay.show_overlays=False;sp.clip_end=1000
bpy.context.view_layer.update()
model.asset_mark()
model.asset_data.description='KILN 06 | Wear-painted heavy salvage robot. Rigid part pivots at shoulders, elbows, wrists, hips, knees, ankles and neck.'
bpy.ops.file.pack_all()
print(len(model.all_objects),'model parts,',len(S.objects),'scene objects,',len(pivots),'pivots',flush=True)
print('Maps',[(i.name,list(i.size)) for i in bpy.data.images if i.packed_file])
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Kiln-06-II.blend'),compress=True)
