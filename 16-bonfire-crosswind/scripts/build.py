"""Crosswind: independent scene with a native animated volume object and light rig."""
from pathlib import Path
import bpy, bmesh, sys, json
from mathutils import Matrix, Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *

assert bpy.app.background and not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Crosswind'
R=np.random.default_rng(6001)
def folder(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
pile=folder('01   |   Split timber')
base=folder('02   |   Strand')
air=folder('03   |   Updraft')
rig=folder('04   |   Exposure')
def obj(name,data,c):
    o=bpy.data.objects.new(name,data)
    c.objects.link(o)
    return o

def mesh(name,coords,faces,shader,smooth=True):
    m=bpy.data.meshes.new(name)
    fs=np.asarray(faces,'i')
    m.vertices.add(len(coords))
    m.vertices.foreach_set('co',np.asarray(coords,'f').ravel())
    m.loops.add(fs.size)
    m.loops.foreach_set('vertex_index',fs.ravel())
    m.polygons.add(len(fs))
    m.polygons.foreach_set('loop_start',np.arange(0,fs.size,fs.shape[1],dtype='i'))
    m.update(calc_edges=True)
    m.materials.append(shader)
    if smooth:m.shade_smooth()
    return m

def attr(me,name,x,kind='FLOAT'):
    me.attributes.new(name,kind,'POINT').data.foreach_set('vector' if kind=='FLOAT_VECTOR' else 'value',np.asarray(x,'i' if kind=='INT' else 'f').ravel())

class Nodes:
    def __init__(self,tree):
        self.tree=tree
        tree.nodes.clear()
    def new(self,typ,args=None,**kw):
        n=self.tree.nodes.new(typ)
        for k,v in kw.items():setattr(n,k,v)
        for k,v in (args or {}).items():
            if isinstance(v,bpy.types.NodeSocket):self.tree.links.new(v,n.inputs[k])
            else:n.inputs[k].default_value=v
        return n
    def __call__(self,typ,args=None,**kw):
        return self.new(typ,args,**kw).outputs[0]
    def math(self,op,x,y=0):
        return self('ShaderNodeMath',{0:x,1:y},operation=op)
    def mul(self,x,y):return self.math('MULTIPLY',x,y)
    def add(self,x,y):return self.math('ADD',x,y)
    def attr(self,name):
        return self.new('ShaderNodeAttribute',attribute_name=name).outputs['Fac']
    def tint(self,value,c):
        return self('ShaderNodeVectorMath',{0:value,1:c},operation='MULTIPLY')
    def mix(self,a,b,c):
        return self('ShaderNodeMixRGB',{0:a,1:b,2:c})
    def noise(self,vec,scale,detail=3,rough=.63):
        return self('ShaderNodeTexNoise',{'Vector':vec,'Scale':scale,'Detail':detail,'Roughness':rough})
    def ramp(self,x,a,b,c=0,d=1):
        return self('ShaderNodeMapRange',{0:x,1:a,2:b,3:c,4:d},interpolation_type='SMOOTHSTEP')
    def layout(self,end):
        depth={}
        def walk(n,d):
            if depth.get(n,-1)>=d:return
            depth[n]=d
            for inp in n.inputs:
                for link in inp.links:walk(link.from_node,d+1)
        walk(end,0)
        for d in set(depth.values()):
            column=[k for k in depth if depth[k]==d]
            for j,k in enumerate(column):k.location=(-275*d,(.5*(len(column)-1)-j)*425)
    def finish(self,node,channel='Surface'):
        self.layout(self.new('ShaderNodeOutputMaterial',{channel:node}))

def material(name,color):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    m.cycles.emission_sampling='NONE'
    return m,Nodes(m.node_tree)

coal,g=material('Ironwood   /   char and ash',(.11,.048,.019))
co=g.new('ShaderNodeTexCoord').outputs['Object']
fiber=g.tint(co,(1.,1.,.075))
string=g.noise(fiber,135,4)
rough=g.noise(co,54,4)
speck=g.noise(co,410,3)
cloud=g.noise(co,6,5)
burn=g.attr('scorch')
rim=g.attr('crosscut')
grain=g.mix(g.ramp(string,.25,.71),(.032,.014,.006,1),(.205,.097,.046,1))
bark=g.mix(g.ramp(cloud,.36,.75),grain,(.045,.026,.013,1))
radius=g.new('ShaderNodeVectorMath',{0:g.tint(co,(1,1,0))},operation='LENGTH').outputs['Value']
annual=g.math('SINE',g.add(g.mul(radius,1180),g.mul(cloud,11)))
endgrain=g.mix(g.ramp(annual,-1,1),(.09,.039,.016,1),(.29,.15,.07,1))
bark=g.mix(rim,bark,endgrain)
char=g.mix(g.ramp(rough,.26,.71),(.003,.002,.0017,1),(.022,.018,.015,1))
color=g.mix(g.ramp(burn,.08,.67),bark,char)
ash=g.mul(g.ramp(burn,.51,1),g.ramp(g.add(rough,g.mul(cloud,.49)),.82,.964))
color=g.mix(ash,color,(.29,.26,.23,1))
fissure=g.attr('seam')
glow=g.mul(g.mul(g.ramp(burn,.44,.92),g.ramp(rough,.28,.71,.12,1)),g.add(g.mul(fissure,4.6),g.mul(g.ramp(speck,.49,.75),.085)))
normal=g('ShaderNodeBump',{'Height':g.add(g.add(string,g.mul(rough,1.2)),g.mul(speck,.47)),'Distance':.0028,'Strength':.56})
g.finish(g('ShaderNodeBsdfPrincipled',{'Base Color':color,'Roughness':g.ramp(rough,.35,.74,.57,.92),'Specular IOR Level':.22,'Normal':normal,
 'Emission Strength':glow,'Emission Color':g.mix(g.ramp(glow,.35,2.75),(1,.024,.001,1),(1,.207,.005,1))}))

def woodmesh(j,log,mat):
    L,r,seed,split=log
    gen=np.random.default_rng(seed)
    n,m=int(258*L)+30,144
    P=surface(log,n,m)
    u,a=np.linspace(0,1,n)[:,None],TAU*np.arange(m)/m
    drift=gen.uniform(0,TAU,14)
    def noise(x,y):
        return sum(np.sin(x*(1+k*.47)+drift[k])*np.cos(y*(1+k*.57)+drift[-1-k]) for k in range(6))/3.
    grain=noise(a*12,u*8)
    ends=(gen.uniform(-1,1,m)+2.1*grain+np.sin(a*5+drift[5]))*(.006 if split else .014)
    P[:,:,2]+=ends*(np.maximum(0,abs(2*u-1)-.86)/.14)**2
    world=P@mat[:3,:3].T+mat[:3,3]
    x,y,z=world.transpose(2,0,1)
    scorched=np.clip(1.36-((x/.98)**2+(y/.91)**2)-.23*z+.26*noise(a*2.4,u*13)+.2*np.sin(12*x+8*y+3*z),0,1)
    # Fractures follow grain and branch at irregular intervals. Warping both axes
    # breaks up the straight lines of a cellular pattern on the cylindrical surface.
    cracks=np.zeros_like(scorched)
    def distance(a):return np.abs((a+np.pi)%TAU-np.pi)
    for _ in range(int(150*r)+4):
        phase=gen.uniform(0,TAU)+.22*np.sin(u*8+gen.uniform(0,6))+.057*grain
        length=np.clip(1-abs(u-gen.uniform(.04,.96))/gen.uniform(.09,.61),0,1)
        cracks+=np.exp(-(distance(a-phase)/gen.uniform(.018,.073))**2)*length
    for _ in range(int(24*L)):
        phi=gen.uniform(0,TAU)
        h=gen.uniform(.01,.99)+.019*grain+.019*np.sin(a*4+phi)
        cracks+=np.exp(-((u-h)*L/.0048)**2-(distance(a-phi)/.89)**2)
    cracks=np.minimum(1,cracks)
    d=.0029*grain+gen.normal(0,.00068,(n,m))-.009*cracks*(.53+scorched*.47)
    P[:,:,0]+=np.cos(a)*d
    P[:,:,1]+=np.sin(a)*d
    caps=[]
    faces=[sides(n,m)]
    for side,k in enumerate([0,n-1]):
        old=k*m+np.arange(m)
        axis=P[k].mean(0)
        for i in range(1,13):
            q=axis+(P[k]-axis)*(1-i/12)
            q[:,2]+=(gen.normal(0,.0018,m)+.002*np.cos(a*7))*np.sin(np.pi*i/12)
            new=(n+len(caps))*m+np.arange(m)
            f=np.stack([old,np.roll(old,-1),np.roll(new,-1),new],1)
            faces.append(f if side else f[:,::-1])
            old=new
            caps.append(q)
    name=f'{"Split" if split else "Branch"} {j+1:02}'
    me=mesh(name,np.concatenate([P.reshape(-1,3)]+caps),np.concatenate(faces),coal)
    attr(me,'scorch',np.r_[scorched.ravel(),np.tile(scorched[0],12),np.tile(scorched[-1],12)])
    attr(me,'seam',np.r_[cracks.ravel()**1.7,np.zeros(24*m)])
    attr(me,'crosscut',np.r_[np.zeros(n*m),np.ones(24*m)])
    ob=obj(name,me,pile)
    ob.matrix_world=Matrix(mat.tolist())
for j,(log,matrix) in enumerate(json.loads((ROOT/'maps/stack.json').read_text())):
    woodmesh(j,log,np.asarray(matrix))
print('Timber',len(pile.objects),flush=True)

def dune(x,y):
    return .010*np.sin(x*8+y*1.7)*np.cos(y*9.9+x*.84)+.006*np.sin(18*x+21*y)+.003*np.sin(36*x-20*y)+.0035*np.sin(y*66+x*.18)
sand,g=material('Ripples   /   dark sand',(.065,.047,.029))
pos=g.new('ShaderNodeNewGeometry').outputs['Position']
radius=g.new('ShaderNodeVectorMath',{0:pos},operation='LENGTH').outputs['Value']
dirt=g.noise(pos,4.7,6)
grit=g.noise(pos,310,3)
scoria=g.noise(pos,34,5)
c=g.mix(g.ramp(g.add(dirt,g.mul(grit,.58)),.51,.95),(.036,.018,.01,1),(.135,.09,.054,1))
soot=g.ramp(g.add(radius,g.mul(dirt,.85)),1.64,.88)
c=g.mix(soot,c,(.013,.011,.011,1))
embers=g.mul(g.ramp(radius,.86,.37),g.ramp(scoria,.461,.72))
g.finish(g('ShaderNodeBsdfPrincipled',{'Base Color':c,'Roughness':g.ramp(dirt,.3,.63,.67,.93),'Specular IOR Level':.23,
 'Normal':g('ShaderNodeBump',{'Height':g.add(grit,scoria),'Distance':.0032,'Strength':.83}),
 'Emission Color':(1,.103,.002,1),'Emission Strength':g.mul(embers,7.5)}))
X,Y=np.meshgrid(np.r_[-25,np.linspace(-5,5,801),25],np.r_[np.linspace(-6.6,3.8,780),np.linspace(4,30,50)])
Z=dune(X,Y)+R.normal(0,.0019,X.shape)+.005
q=(np.arange(len(Y)-1)[:,None]*X.shape[1]+np.arange(X.shape[1]-1)).ravel()
obj('Night beach',mesh('Beach',np.stack((X,Y,Z),-1).reshape(-1,3),np.stack((q,q+1,q+X.shape[1]+1,q+X.shape[1]),1),sand),base)

def nodes(o,name):
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for mode in ('INPUT','OUTPUT'):ng.interface.new_socket('Geometry',in_out=mode,socket_type='NodeSocketGeometry')
    o.modifiers.new(name,'NODES').node_group=ng
    g=Nodes(ng)
    return g,g('NodeGroupInput')

def scatter(label,points,scales,turns,palette):
    libs=bpy.data.collections.new(label+' samples')
    for j,(c,glow) in enumerate(palette):
        m,t=material(label+str(j),c)
        t.finish(t('ShaderNodeBsdfPrincipled',{'Base Color':(*c,1),'Roughness':.85,'Emission Color':(1,.124,.003,1),'Emission Strength':glow}))
        bm=bmesh.new()
        bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
        for v in bm.verts:v.co=Vector(np.array(v.co)*R.uniform(.71,1.13,3)*[1,.76,.7])
        me=bpy.data.meshes.new(label)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        obj(label,me,libs)
    me=bpy.data.meshes.new(label)
    me.from_pydata(points.tolist(),[],[])
    attr(me,'stretch',scales,'FLOAT_VECTOR')
    attr(me,'orient',turns,'FLOAT_VECTOR')
    attr(me,'variation',R.integers(0,len(palette),len(points)),'INT')
    g,geo=nodes(obj(label,me,base),label+' scattering')
    def field(key,t='FLOAT_VECTOR'):return g('GeometryNodeInputNamedAttribute',{'Name':key},data_type=t)
    samples=g('GeometryNodeCollectionInfo',{'Collection':libs,'Separate Children':True})
    inst=g('GeometryNodeInstanceOnPoints',{'Points':geo,'Instance':samples,'Pick Instance':True,'Instance Index':field('variation','INT'),
        'Rotation':g('FunctionNodeEulerToRotation',{0:field('orient')}),'Scale':field('stretch')})
    g.layout(g.new('NodeGroupOutput',{0:inst}))

for j,name in enumerate(['Basalt','Ash flakes','Coal bed']):
    n=[14600,4800,1100][j]
    if j==0:
        x,y=R.uniform(-4.3,4.3,n),R.uniform(-4.6,3.2,n)
        radii=np.clip(R.lognormal(-4.94,.73,n),.002,.061)
        palette=[((.123,.075,.057),0),((.036,.03,.032),0),((.075,.064,.051),0),((.067,.063,.065),0)]
    else:
        x,y=R.normal(0,.78 if j==1 else .32,(2,n))
        radii=R.uniform(.004,.031,n)*(.67 if j==1 else 1.34)
        palette=[((.028,.025,.022),0),((.011,.009,.008),0),((.151,.13,.114),0)] if j==1 else [((.019,.013,.012),k) for k in [0,0,.18,.65,2.5,5]]
    points=np.stack([x,y,dune(x,y)+.005+radii*.19],1)
    scatter(name,points,radii[:,None]*R.uniform([.76,.68,.35],[1.68,1,.76],(n,3)),R.uniform([-.45,-.48,-3],[.45,.48,3],(n,3)),palette)

world=scene.world=bpy.data.worlds.new('Indigo dusk')
world.use_nodes=True
g=Nodes(world.node_tree)
z=g.new('ShaderNodeSeparateXYZ',{0:g.new('ShaderNodeTexCoord').outputs['Generated']}).outputs['Z']
sky=g.mix(g.ramp(z,-.036,.32),(.0042,.0048,.0098,1),(.0017,.0021,.0051,1))
g.layout(g.new('ShaderNodeOutputWorld',{'Surface':g('ShaderNodeBackground',{'Color':sky})}))

camera=bpy.data.cameras.new('Nocturne  •  45mm')
c=scene.camera=obj('Low tripod',camera,rig)
c.location=(-.084,-7.95,.38)
c.rotation_euler=(np.pi/2,0,0)
camera.lens=45
camera.sensor_width=36
camera.shift_y=.130
camera.dof.use_dof=True
camera.dof.focus_distance=7.68
camera.dof.aperture_fstop=2.8
camera.dof.aperture_blades=9
scene.render.engine='CYCLES'
scene.frame_start,scene.frame_end=1,240
r=scene.render
r.resolution_x,r.resolution_y,r.resolution_percentage=1920,1080,100
r.fps=30
r.image_settings.file_format='PNG'
r.image_settings.color_mode='RGB'
r.image_settings.color_depth='16'
r.filepath='//frames/cw_####'
r.use_persistent_data=True
cy=scene.cycles
cy.use_denoising=True
cy.denoiser='OPENIMAGEDENOISE'
cy.samples=64
cy.adaptive_min_samples=8
cy.adaptive_threshold=.032
cy.max_bounces=3
cy.glossy_bounces=2
cy.diffuse_bounces=1
cy.volume_bounces=0
cy.volume_biased=True
cy.volume_step_rate=.89
cy.sample_clamp_indirect=6.
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
print('Ground and wood ready',flush=True)

data=np.load(ROOT/'maps/lighting.npz')
power=data['power']
for j,xyz in enumerate(data['lights']):
    light=bpy.data.lights.new('Firelight','POINT')
    light.color=(1,.37,.083)
    light.shadow_soft_size=.144
    ob=obj(f'Flicker {j:02d}',light,rig)
    ob.location=xyz
    for k,p in enumerate(power[:,j]):
        light.energy=float(521*p)
        light.keyframe_insert('energy',frame=k+1)

cache=bpy.data.volumes.new('GPU fire')
cache.filepath=str(ROOT/'volumes/crosswind_0001.vdb')
cache.is_sequence=True
cache.frame_start=1
cache.frame_duration=240
cache.sequence_mode='REPEAT'
flame=obj('Plume',cache,air)
flame.visible_diffuse=flame.visible_shadow=False
hot,g=material('Blackbody   /   carbon sparks',(1,.32,.018))
v=g.attr('incandescence')
sm=g.attr('soot')
temp=g.ramp(v,.05,.77,1140,2580)
black=g('ShaderNodeBlackbody',{0:temp})
chromatic=g.tint(black,(1,.91,.44))
E=g.mul(g.math('POWER',v,3.6),45.)
vol=g('ShaderNodeEmission',{'Color':chromatic,'Strength':E})
pos=g.new('ShaderNodeNewGeometry').outputs['Position']
z=g.new('ShaderNodeSeparateXYZ',{0:pos}).outputs[2]
soot=g.mul(sm,g.mul(g.ramp(z,.75,1.60),g.ramp(z,2.07,3.2,1,0)))
smoke=g('ShaderNodeEmission',{'Color':(1,.35,.117,1),'Strength':g.mul(soot,.15)})
ext=g('ShaderNodeVolumeAbsorption',{'Density':g.mul(sm,.34),'Color':(.72,.45,.29,1)})
g.finish(g('ShaderNodeAddShader',{0:ext,1:g('ShaderNodeAddShader',{0:vol,1:smoke})}),'Volume')
cache.materials.append(hot)

def embers():
    points=cinders(data['sparks'])
    f,x,y,z,vx,vy,vz,r,age=points.T
    speed=np.linalg.norm(points[:,4:7],axis=1)
    hot=np.clip(1.-age**2,0,1)*np.clip((2.88-z)*2.95,0,1)
    size=1.42*r*hot**.26
    me=bpy.data.meshes.new('Advection paths')
    me.from_pydata(points[:,1:4].tolist(),[],[])
    attr(me,'instant',f,'INT')
    attr(me,'stream',points[:,4:7],'FLOAT_VECTOR')
    attr(me,'diameter',np.column_stack([size,size,size+.0024*speed*hot**.3]),'FLOAT_VECTOR')
    attr(me,'intensity',hot)
    c,t=material('Cinders',(1,.13,.033))
    energy=t.new('ShaderNodeAttribute',attribute_name='intensity',attribute_type='INSTANCER').outputs['Fac']
    t.finish(t('ShaderNodeEmission',{'Color':t.mix(t.ramp(energy,.14,1),(1,.034,.001,1),(1,.49,.088,1)),
                                     'Strength':t.mul(t.math('POWER',energy,1.68),48)}))
    ob=obj('Lifted embers',me,air)
    ob.visible_diffuse=ob.visible_shadow=False
    g,geo=nodes(ob,'Flight   /   shutter streaks')
    field=lambda name,kind='FLOAT_VECTOR':g('GeometryNodeInputNamedAttribute',{'Name':name},data_type=kind)
    tick=g.new('GeometryNodeInputSceneTime').outputs['Frame']
    k=g.math('FLOORED_MODULO',g.math('SUBTRACT',g.math('ROUND',tick),1),240)
    selected=g.math('LESS_THAN',g.math('ABSOLUTE',g.math('SUBTRACT',k,field('instant','INT'))),.5)
    pt=g('GeometryNodeMeshToPoints',{'Mesh':geo,'Selection':selected})
    sphere=g('GeometryNodeMeshIcoSphere',{'Radius':1.,'Subdivisions':2})
    spark=g('GeometryNodeSetMaterial',{'Geometry':sphere,'Material':c})
    inst=g('GeometryNodeInstanceOnPoints',{'Points':pt,'Instance':spark,'Scale':field('diameter'),
         'Rotation':g('FunctionNodeAlignRotationToVector',{'Vector':field('stream')},axis='Z')})
    g.layout(g.new('NodeGroupOutput',{0:inst}))
embers()

tree=scene.compositing_node_group=bpy.data.node_groups.new('Tungsten   /   halation','CompositorNodeTree')
tree.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
g=Nodes(tree)
image=g.new('CompositorNodeRLayers').outputs['Image']
image=g('CompositorNodeGlare',{'Image':image,'Type':'Bloom','Threshold':2.3,'Strength':.115,'Size':.55,'Quality':'High'})
g.layout(g.new('NodeGroupOutput',{0:image}))
scene.frame_set(112)
bpy.context.window.workspace.name='Crosswind   /   Astra'
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_perspective='CAMERA'
        sp.shading.background_type='VIEWPORT'
        sp.shading.background_color=(.006,.006,.011)
        sp.shading.color_type='MATERIAL'
        sp.overlay.show_overlays=False
bpy.context.view_layer.update()
print(scene.statistics(bpy.context.view_layer),flush=True)
path=ROOT/sys.argv[-1]
assert path.parent==ROOT and path.suffix=='.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
bpy.ops.file.make_paths_relative()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
