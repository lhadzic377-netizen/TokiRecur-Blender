from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import bpy, numpy as np
from math import sin,cos,pi,radians
from mathutils import Vector as V
from water import animate
assert bpy.app.background and not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='After Rain'
rng=np.random.default_rng(533)
R=rng.uniform

def put(name,data=None,parent=None):
    o=bpy.data.objects.new(name,data)
    s.collection.objects.link(o)
    o.parent=parent
    return o

stage=put('Macro stage')
stage.scale=(.001,)*3
leaf=put('Petiole  •  recoil',None,stage)
def node(tree,typ,inputs=None,**attrs):
    n=tree.nodes.new(typ)
    for k,v in attrs.items(): setattr(n,k,v)
    for k,v in (inputs or {}).items():
        if isinstance(v,bpy.types.NodeSocket): tree.links.new(v,n.inputs[k])
        else: n.inputs[k].default_value=v
    return n

def tidy(tree,end):
    ranks={}
    def walk(n,r):
        if ranks.get(n,-1)>=r: return
        ranks[n]=r
        for i in n.inputs:
            for link in i.links: walk(link.from_node,r+1)
    walk(end,0)
    for r in set(ranks.values()):
        for i,n in enumerate(n for n in ranks if ranks[n]==r):
            n.location=(-r*305,-i*440)
def mat(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    t=m.node_tree
    t.nodes.clear()
    return m,t
def finish(t,bs):
    tidy(t,node(t,'ShaderNodeOutputMaterial',{'Surface':bs.outputs[0]}))
def image(name,data=False):
    im=bpy.data.images.load(str(ROOT/'maps'/(name+'.png')),check_existing=True)
    if data: im.colorspace_settings.name='Non-Color'
    return im
def tex(t,name,data=False):
    return node(t,'ShaderNodeTexImage',image=image(name,data),extension='EXTEND').outputs[0]
def leaf_shader():
    m,t=mat('Cuticle  •  chlorophyll',(.19,.53,.025))
    color=node(t,'ShaderNodeVectorMath',{0:tex(t,'chlorophyll'),1:(.78,1,.72)},operation='MULTIPLY').outputs[0]
    holes=node(t,'ShaderNodeTexImage')
    holes.name='Wet contact'
    color=node(t,'ShaderNodeVectorMath',{0:color,1:holes.outputs[0]},operation='MULTIPLY').outputs[0]
    detail=tex(t,'cuticle',True)
    normal=node(t,'ShaderNodeBump',{'Height':detail,'Distance':.00068,'Strength':.56}).outputs[0]
    normal=node(t,'ShaderNodeBump',{'Normal':normal,'Height':tex(t,'ribs',True),'Distance':.0012,'Strength':.63}).outputs[0]
    bs=node(t,'ShaderNodeBsdfPrincipled',{'Base Color':color,'Normal':normal,'Roughness':tex(t,'wax',True),'IOR':1.34,'Coat Weight':.06,'Coat Roughness':.29})
    tr=node(t,'ShaderNodeBsdfTranslucent',{'Color':color,'Normal':normal})
    finish(t,node(t,'ShaderNodeMixShader',{0:.46,1:bs.outputs[0],2:tr.outputs[0]}))
    return m
tissue=leaf_shader()
mid,t=mat('Vascular gold',(.62,.78,.092))
finish(t,node(t,'ShaderNodeMixShader',{0:.43,1:node(t,'ShaderNodeBsdfPrincipled',{'Base Color':(.48,.68,.087,1),'Roughness':.44}).outputs[0],2:node(t,'ShaderNodeBsdfTranslucent',{'Color':(.64,.87,.18,1)}).outputs[0]}))
water,t=mat('Freshwater  •  1.333',(.36,.72,.91))
finish(t,node(t,'ShaderNodeBsdfGlass',{'Color':(.976,.996,1,1),'Roughness':.012,'IOR':1.333},distribution='BECKMANN'))
def geom(name,p,f,m,parent,uv=None):
    me=bpy.data.meshes.new(name)
    me.from_pydata(p,[],f)
    me.materials.append(m)
    me.shade_smooth()
    if uv is not None:
        ix=np.empty(len(me.loops),'i')
        me.loops.foreach_get('vertex_index',ix)
        me.uv_layers.new(name='Lamina').data.foreach_set('uv',np.array(uv,'f')[ix].ravel())
    return put(name,me,parent)
def curve(name,pts,rs,m,parent):
    cu=bpy.data.curves.new(name,'CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=1
    cu.bevel_resolution=3
    sp=cu.splines.new('POLY')
    sp.points.add(len(pts)-1)
    for pt,p,r in zip(sp.points,pts,rs):
        pt.co=(*p,1)
        pt.radius=r
    cu.materials.append(m)
    return put(name,cu,parent)

def loc(h,u):
    a=abs(u)
    w=(2.3+74*max(0,sin(pi*h/471))**.88)*(1+.03*sin(h*.063)+.022*sin(h*.113))
    w*=1+u*.094*sin(h*.039+.2)
    edge=(h*.131+.17*sin(.28*h)+.63*(u>0))%1
    w+=a**6*min(1,h/14)*(2.8*(edge-.4)+.43*sin(h*3.1))
    x=.312*h+.00104*h*h+1.74*sin(.053*h)+u*w
    y=.014*h+.00024*h*h+w*(-.085*u-.205*a**1.3+.076*u*sin(.037*h))
    y+=a**1.5*(3.8*sin(.12*h+u*3)+1.1*sin(.327*h-6*u))+.71*sin(7*u+.3*h)*a
    y+=.57*cos(2*pi*(h-60*a)/24)*sin(pi*a)+.12*sin(u*65+h*.095)
    z=7+h+u*u*(3.2*sin(.068*h+2*u)+1.72*cos(.27*h-.7*u))*min(1,h/20)
    return V((x,y,z))
def sheet():
    H,W=820,106
    pts,uv,faces=[],[],[]
    for i in range(H+1):
        h=400*i/H
        for j in range(W+1):
            u=2*j/W-1
            pts.append(loc(h,u))
            uv.append((j/W,i/H))
            k=i*(W+1)+j
            if i*j: faces.append((k-W-2,k-W-1,k,k-1))
    return geom('Lamina  •  serrulate',pts,faces,tissue,leaf,uv)
hero=sheet()
hero.cycles.is_caustics_receiver=True
hs=np.linspace(0,395,300)
curve('Midrib',[loc(h,0)+V((0,-.19,0)) for h in hs],[.43+h*.0067 for h in hs],mid,leaf)
for side in [-1,1]:
    hs=np.linspace(.5,320,880)
    curve('Margin',[loc(h,side) for h in hs],[.16+.09*(.5+.5*sin(h)) for h in hs],mid,leaf)

def dew():
    pts,scale,rot=[],[],[]
    M,N=2432,1024
    wet=np.ones((M,N),'f')
    wet*=1-.45/(1+np.exp(-np.linspace(-9,9,N)))
    def bead(h,u,r,elong=1):
        p=loc(h,u)
        if any((q-p).length<(r+size[0])*.98 for q,size in zip(pts,scale)): return
        v=(loc(h+.1,u)-loc(h-.1,u)).normalized()
        across=(loc(h,u+.002)-loc(h,u-.002)).normalized()
        n=across.cross(v).normalized()
        from mathutils import Matrix
        q=Matrix((v.cross(n),v,n)).transposed().to_quaternion()
        pts.append(p+n*r*R(.31,.57))
        dy=(loc(h+.1,u)-loc(h-.1,u)).length*2000/M
        dx=max(.008,(loc(h,u+.001)-loc(h,u)).length*2000/N)
        x,y=N*(u+1)/2,h*M/400
        w,hp=r*1.6/dx,r*elong*1.6/dy
        a,b=max(0,int(x-w)),min(N,int(x+w+1))
        c,d=max(0,int(y-hp)),min(M,int(y+hp+1))
        yy,xx=np.ogrid[c:d,a:b]
        dist=np.sqrt(((xx-x)*dx/r)**2+((yy-y)*dy/r/elong)**2)
        wet[c:d,a:b]*=(1-.39*np.exp(-2*dist**2)-.73*np.exp(-((dist-.89)/.34)**2))
        scale.append((r,r*elong,r*R(.69,.98)))
        rot.append(tuple(q.to_euler()))
    for h,u,r,e in [(130,.16,6.3,1.65),(183,.32,4.74,1.34),(98,-.12,4,1.12),(151,-.68,4.32,1.17),(51,.55,3.7,1.31),(115,.68,3.5,1.1),(211,-.44,3.23,1.16),(23,.61,2.18,1.11)]:
        bead(h,u,r,e)
    for i in range(1650):
        h=R(3,320)
        u=R(-1,1) if i%2 else R(.05,.94)
        if abs(u)<.05: continue
        r=(.27+3.14*R(0,1)**3.3)*min(1,(h+9)/50)
        bead(h,u,r,R(.9,1.26))
    for i in range(180):
        bead(R(3,260),rng.choice([-1,1]),R(.26,1.34))
    mask=bpy.data.images.new('Wet contact  •  footprint',N,M,alpha=False,float_buffer=False)
    mask.colorspace_settings.name='Non-Color'
    pixels=np.ones((M,N,4),'f')
    pixels[:,:,:3]=wet[:,:,None]
    mask.pixels.foreach_set(pixels.ravel())
    mask.pack()
    tissue.node_tree.nodes['Wet contact'].image=mask
    me=bpy.data.meshes.new('Dew anchors')
    me.from_pydata(pts,[],[])
    for key,values in [('size',scale),('angles',rot)]:
        me.attributes.new(key,'FLOAT_VECTOR','POINT').data.foreach_set('vector',np.array(values,'f').ravel())
    o=put('Condensation  •  surface tension',me,leaf)
    o.cycles.is_caustics_caster=True
    tree=bpy.data.node_groups.new('Dew  •  oriented by leaf normal','GeometryNodeTree')
    for side in ['INPUT','OUTPUT']: tree.interface.new_socket('Geometry',in_out=side,socket_type='NodeSocketGeometry')
    o.modifiers.new('Droplets','NODES').node_group=tree
    def attr(key): return node(tree,'GeometryNodeInputNamedAttribute',{'Name':key},data_type='FLOAT_VECTOR').outputs['Attribute']
    orb=node(tree,'GeometryNodeMeshIcoSphere',{'Radius':1,'Subdivisions':3}).outputs[0]
    smooth=node(tree,'GeometryNodeSetShadeSmooth',{'Geometry':orb}).outputs[0]
    instance=node(tree,'GeometryNodeSetMaterial',{'Geometry':smooth,'Material':water}).outputs[0]
    geo=node(tree,'GeometryNodeInstanceOnPoints',{'Points':node(tree,'NodeGroupInput').outputs[0],'Instance':instance,'Scale':attr('size'),'Rotation':node(tree,'FunctionNodeEulerToRotation',{0:attr('angles')}).outputs[0]})
    tidy(tree,node(tree,'NodeGroupOutput',{0:geo.outputs[0]}))
    print('Dew instances',len(pts))
dew()
animate(stage,water,leaf)
def backdrop():
    m,t=mat('Canopy  •  distant forest',(.025,.109,.035))
    finish(t,node(t,'ShaderNodeEmission',{'Color':tex(t,'canopy'),'Strength':1.1}))
    m.cycles.emission_sampling='NONE'
    bg=geom('Far bank',[(-816,1620,-459),(816,1620,-459),(816,1620,459),(-816,1620,459)],[(0,1,2,3)],m,stage,[(0,0),(1,0),(1,1),(0,1)])
    bg.visible_shadow=False
    for i,(x,y,z,tilt,scale) in enumerate([(264,336,14,-.39,1.1),(231,408,-204,.32,1.13),(545,880,-35,-.77,1.23),(-536,1190,180,.82,1.3)]):
        new=hero.copy()
        s.collection.objects.link(new)
        new.name='Canopy   '+str(i+1)
        new.parent=stage
        new.location=(x,y,z)
        new.rotation_euler=(.15*sin(i*3),tilt-.48,.26)
        new.scale=(scale,)*3
        new.visible_shadow=False
backdrop()
cam=bpy.data.cameras.new('Macro   /   100 mm')
c=s.camera=put('Locked focus',cam)
c.location=(0,-2.53,0)
c.rotation_euler=(pi/2,0,0)
cam.lens=100
cam.dof.use_dof=True
cam.dof.focus_distance=2.533
cam.dof.aperture_fstop=1.15
cam.dof.aperture_blades=9
s.world=bpy.data.worlds.new('Overcast skylight')
w=s.world.node_tree
co=node(w,'ShaderNodeTexCoord').outputs['Generated']
noise=node(w,'ShaderNodeTexNoise',{'Vector':co,'Scale':4,'Detail':6,'Roughness':.62}).outputs[0]
ramp=node(w,'ShaderNodeValToRGB',{0:noise})
ramp.color_ramp.elements[0].position=.32
ramp.color_ramp.elements[0].color=(.001,.007,.013,1)
ramp.color_ramp.elements[1].position=.72
ramp.color_ramp.elements[1].color=(.33,.92,1.43,1)
ramp.color_ramp.elements.new(.54).color=(.016,.068,.051,1)
w.links.new(ramp.outputs[0],w.nodes['Background'].inputs[0])
tidy(w,w.nodes['World Output'])
def light(name,p,aim,power,color,w,h):
    data=bpy.data.lights.new(name,'AREA')
    data.shape='ELLIPSE'
    data.cycles.is_caustics_light=name=='Skylight'
    data.energy=power
    data.color=color
    data.size=w
    data.size_y=h
    ob=put(name,data)
    ob.location=p
    ob.rotation_euler=(V(aim)-V(p)).to_track_quat('-Z','Y').to_euler()
light('Spring sun',(-.19,.31,.51),(.046,0,.14),11,(1,.97,.65),.23,.18)
light('Skylight',(-.43,-.34,.38),(.08,0,.1),2.35,(.71,.9,1),.28,.39)
light('Edge',(.32,-.12,.29),(.03,0,.12),.83,(1,.91,.62),.057,.24)
light('Valley bounce',(-.13,-.27,-.31),(0,0,.01),.64,(.27,.51,.88),.52,.14)

def card(name,position,size,color,strength):
    m,t=mat(name,color)
    uv=node(t,'ShaderNodeTexCoord').outputs['Generated']
    cloud=node(t,'ShaderNodeTexNoise',{'Vector':uv,'Scale':18 if name=='Moss' else 6.7,'Detail':6,'Roughness':.66}).outputs[0]
    dapple=node(t,'ShaderNodeMapRange',{0:cloud,1:.36,2:.67,3:strength*.033,4:strength*1.49},clamp=True)
    finish(t,node(t,'ShaderNodeEmission',{0:(*color,1),1:dapple.outputs[0]}))
    m.cycles.emission_sampling='NONE'
    a,b=size
    pts=[]
    for phi in np.linspace(0,2*pi,112,endpoint=False):
        r=1+.15*cos(8*phi+.32)+.09*sin(21*phi)+.045*sin(37*phi)
        pts.append((a*r*cos(phi),b*r*sin(phi),0))
    ob=geom(name,pts,[tuple(range(len(pts)))],m,stage)
    ob.location=position
    ob.rotation_euler=(V((0,0,-70))-ob.location).to_track_quat('Z','Y').to_euler()
    ob.visible_camera=ob.visible_shadow=ob.visible_diffuse=False
    ob.hide_set(True)
card('Cloud break',(-130,411,319),(600,146),(.48,.84,1),5.5)
card('Sky sliver',(-426,370,126),(40,398),(.18,.64,1),12)
card('Sky sliver R',(430,385,26),(26,365),(.18,.66,1),11)
card('Break in canopy',(-207,-468,302),(108,85),(.89,.975,1),51)
card('Moss',(-18,534,-41),(362,210),(.081,.249,.126),.56)
card('Daylight',(205,-307,317),(82,69),(.51,.78,1),31)
card('Forest floor',(45,-447,-203),(280,106),(.042,.111,.067),.57)
s.render.engine='CYCLES'
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=1920,1080,100
s.render.fps=30
s.frame_start,s.frame_end=1,240
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=98
s.render.filepath='//frames/rain_####'
s.render.use_persistent_data=True
s.render.use_motion_blur=True
s.render.motion_blur_shutter=.28
cy=s.cycles
cy.samples=72
cy.adaptive_min_samples=8
cy.adaptive_threshold=.027
cy.use_denoising=True
cy.max_bounces=12
cy.diffuse_bounces=2
cy.transmission_bounces=10
cy.glossy_bounces=5
cy.sample_clamp_indirect=12
cy.blur_glossy=.12
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
t=s.compositing_node_group=bpy.data.node_groups.new('After rain   /   Optical diffusion','CompositorNodeTree')
t.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
img=node(t,'CompositorNodeRLayers').outputs['Image']
glare=node(t,'CompositorNodeGlare',{'Image':img,'Type':'Bloom','Quality':'High','Threshold':2.3,'Strength':.095,'Size':.47})
tidy(t,node(t,'NodeGroupOutput',{0:glare.outputs[0]}))
s.frame_set(157)
bpy.context.window.workspace.name='After Rain'
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        sp=a.spaces.active
        sp.overlay.show_overlays=False
        sp.shading.color_type='MATERIAL'
        sp.shading.background_type='VIEWPORT'
        sp.shading.background_color=(.005,.021,.017)
        sp.region_3d.view_perspective='CAMERA'
        sp.region_3d.view_camera_zoom=12
bpy.context.view_layer.update()
print('Keys',bpy.data.objects['01  •  Pendant'].data.shape_keys.eval_time)
bpy.ops.file.pack_all()
dest=ROOT/sys.argv[-1]
assert dest.parent==ROOT and dest.suffix=='.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
