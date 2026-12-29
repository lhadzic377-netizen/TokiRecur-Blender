group('08   /   Gulf shallows')
water=mat('Bay | shallow water',(.024,.064,.092),.109,.311)
t=water.node_tree;b=t.nodes['Principled BSDF']
b.inputs['IOR'].default_value=1.333;b.inputs['Coat Weight'].default_value=.41
coord=node(t,'TexCoord',-1330,52)
last=None
for i,(scales,strength,distance) in enumerate([((.069,.216,.2),.57,.51),((.21,1.21,.4),.53,.163),((1.3,4.1,1),.48,.039)]):
    mapn=node(t,'VectorMath',-1030,-296*i);mapn.operation='MULTIPLY'
    t.links.new(coord.outputs['Object'],mapn.inputs[0]);mapn.inputs[1].default_value=scales
    nd=node(t,'TexNoise',-820,-295*i);nd.inputs['Scale'].default_value=1.0;nd.inputs['Detail'].default_value=3.
    t.links.new(mapn.outputs[0],nd.inputs['Vector'])
    bmp=node(t,'Bump',-612+144*i,-328*i);bmp.inputs['Strength'].default_value=strength;bmp.inputs['Distance'].default_value=distance
    t.links.new(nd.outputs[0],bmp.inputs['Height'])
    if last:t.links.new(last,bmp.inputs['Normal'])
    last=bmp.outputs[0]
t.links.new(last,b.inputs['Normal'])
mesh('Far water',[(-30000,-30000,-.27),(30000,-30000,-.27),(30000,43,-.27),(-30000,43,-.27)],[(0,1,2,3)],water)
def swell():
    nx=1353;ny=925
    x,y=np.meshgrid(np.linspace(-245,310,nx),np.linspace(-433,1,ny))
    z=np.zeros_like(x)
    for k in range(23):
        angle=.927+rnd.random()*1.1
        wave=2*pi/(2.11+18.7*(1-k/23.)**3)
        z+=(.008+.011*(1-k/23.))*np.sin((x*cos(angle)+y*sin(angle))*wave+rnd.random()*pi*2)
    g=bpy.data.meshes.new('Lagoon | wind ripples')
    g.vertices.add(nx*ny)
    g.vertices.foreach_set('co',np.stack([x,y,z],2).astype('f').ravel())
    j=(np.arange(ny-1)[:,None]*nx+np.arange(nx-1)).astype('i').ravel()
    quads=np.stack((j,j+1,j+nx+1,j+nx),1)
    g.loops.add(quads.size);g.loops.foreach_set('vertex_index',quads.ravel())
    g.polygons.add(len(j));g.polygons.foreach_set('loop_start',np.arange(len(j),dtype='i')*4)
    g.polygons.foreach_set('use_smooth',np.ones(len(j),bool))
    g.materials.append(water);g.update();obj('Wave field | lagoon',g)
swell()
group('09   /   Plume • incandescent light')
def fire(name,c,power,opacity,scale):
    m=mat(name,c)
    t=m.node_tree;t.nodes.clear()
    output=node(t,'OutputMaterial',696,0)
    shader=node(t,'Emission',69,0);shader.inputs[0].default_value=(*c,1)
    transp=node(t,'BsdfTransparent',69,219)
    mix=node(t,'MixShader',413,56)
    t.links.new(transp.outputs[0],mix.inputs[1]);t.links.new(shader.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],output.inputs[0])
    co=node(t,'TexCoord',-1322,0)
    a=node(t,'VectorMath',-1100,0);a.operation='MULTIPLY';a.inputs[1].default_value=(scale,scale,scale*.175)
    t.links.new(co.outputs['Object'],a.inputs[0])
    n=node(t,'TexNoise',-869,0);n.inputs['Scale'].default_value=1.6;n.inputs['Detail'].default_value=5;n.inputs['Roughness'].default_value=.64
    t.links.new(a.outputs[0],n.inputs[0])
    lum=mathnode(t,'MULTIPLY',n.outputs[0],power*1.94,-234,-91)
    t.links.new(lum,shader.inputs[1])
    mult=mathnode(t,'MULTIPLY',mathnode(t,'SUBTRACT',n.outputs[0],.303,-633,164),4.29*opacity,-341,206)
    t.links.new(mult,mix.inputs[0])
    return m
blaze=fire('Plume | white-gold', (1.,.49,.139),43.,1.65,.86)
orange=fire('Plume | peach', (1.,.179,.011),15.4,.712,1.31)
reddish=fire('Plume | amber', (1.,.059,.005),5.9,.373,1.4)
violet=fire('Plume | rose aura', (1.,.139,.058),4.4,.174,.677)
light=emit('Incandescence',(1.,.474,.137),53.)
for j in range(3):
    n=[14,13,8][j]
    for i in range(n):
        a=2*pi*i/n+.211*j
        outer=3.17 if j==0 else 1.94 if j==1 else .834
        length=rnd.uniform(15.92,27.67)
        x0=outer*cos(a);y0=outer*sin(a)
        rows=[]
        for m0 in np.linspace(0,1,45):
            z=49.47-m0*length
            radius=(.436+.421*sin(pi*m0)**.631+.416*m0)*(1.-m0**8)*(.941+.096*sin(29*m0+i))+.016
            x=x0*(1+.137*m0)+.21*m0*sin(m0*17+i)
            y=y0*(1+.159*m0)+.193*m0*sin(m0*24+i)
            rows.extend([(x+radius*cos(k*pi/8),y+radius*sin(k*pi/8),z) for k in range(16)])
        f=[(r*16+k,r*16+(k+1)%16,r*16+(k+1)%16+16,r*16+k+16) for r in range(44) for k in range(16)]
        o=mesh('Core • filament',rows,f,blaze if j!=0 or i%3 else orange,smooth=True)
        o.visible_shadow=False
for k,(r,paintmat) in enumerate([(4.04,blaze),(5.026,orange),(5.627,reddish),(6.575,violet)]):
    v=[];f=[]
    for i in range(130):
        u=i/129;z=49.24-u*43.4
        for j in range(103):
            a=j*2*pi/103
            R=r*(.639+.481*(1-exp(-5.31*u))+.183*sin(17.3*u+k*.187)*u**.56+.69*u*u)
            R+=u*(.618*cos(11*a+21*u)+.596*sin(13*a+16.22*u)+.461*sin(31*a+32*u))
            v.append((R*cos(a),R*sin(a),z))
            if i<129:
                idx=i*103+j;nxt=i*103+(j+1)%103
                f.append((idx,nxt,nxt+103,idx+103))
    o=mesh('Turbulent exhaust • veil',v,f,paintmat,smooth=True);o.visible_shadow=False
B=Batch()
for i in range(325):
    a=rnd.uniform(0,2*pi);z=rnd.uniform(12.4,48.7);r=rnd.uniform(5.,8.3)+(49-z)*.28
    x=r*cos(a);y=r*sin(a)
    B.rod((x,y,z),(x+.18*cos(a),y+.18*sin(a),z-rnd.uniform(.078,.95)),rnd.uniform(.014,.058),rnd.choice([light,al,al,gal,white]),4,.004)
B.flush('Ice and sparks • airborne')
def volume(name,density,glow):
    a=bpy.data.volumes.new(name);a.filepath=str(P/(name+'.vdb'));a.display.density=1.434
    m=bpy.data.materials.new(name+' | VDB');m.use_nodes=True
    t=m.node_tree;t.nodes.clear()
    info=node(t,'VolumeInfo',-1119,216)
    vol=node(t,'VolumePrincipled',43,0)
    vol.inputs['Color'].default_value=(.944,.947,.956,1)
    vol.inputs['Anisotropy'].default_value=.153
    vol.inputs['Density Attribute'].default_value=''
    vol.inputs['Color Attribute'].default_value=''
    t.links.new(mathnode(t,'MULTIPLY',info.outputs['Density'],density,-337,269),vol.inputs['Density'])
    if glow:
        attr=node(t,'Attribute',-981,-160);attr.attribute_name='ember'
        power=mathnode(t,'POWER',attr.outputs['Fac'],2.78,-717,-97)
        heat=mathnode(t,'MULTIPLY',info.outputs['Density'],power,-505,-154)
        t.links.new(mathnode(t,'MULTIPLY',heat,glow,-281,-184),vol.inputs['Emission Strength'])
        hue=node(t,'ValToRGB',-488,-447)
        hue.color_ramp.elements[0].color=(1.,.096,.004,1)
        hue.color_ramp.elements[1].color=(1.,.586,.139,1)
        t.links.new(attr.outputs['Fac'],hue.inputs[0]);t.links.new(hue.outputs[0],vol.inputs['Emission Color'])
    t.links.new(vol.outputs[0],node(t,'OutputMaterial',377).inputs['Volume'])
    a.materials.append(m)
    ob=obj(name,a);return ob
group('10   /   Steam • 3D OpenVDB')
volume('GroundCloud',.692,6.21)
volume('Venting',.469,0)
group('11   /   Cinematography')
def illum(name,power,loc,col,r,kind='POINT'):
    data=bpy.data.lights.new(name,kind)
    data.energy=power;data.color=col
    o=obj(name,data);o.location=loc
    if kind=='SUN':
        data.angle=radians(r);o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    else:data.shadow_soft_size=r
    return o
illum('Morning sun',7.71,(5.7,1.09,2.11),(1.,.687,.394),.91,'SUN')
illum('Skylight',1.56,(-3.16,-6,4.7),(.54,.693,1.),6.5,'SUN')
illum('Flame spill',374000.,(2,-9,43),(1.,.291,.053),6.87)
for z,e,r in [(44,77100,3.83),(33,162000,5.3),(23,291000,6.72),(11,360000,9.4)]:
    illum('Ignition | core',e,(0,0,z),(1.,.297,.062),r)
for x,y,z,e in [(-21,3,14,175000),(23,-1,16,298000),(45,6,14,172000),(-32,-6,23,83500),(16,-9,29,124000)]:
    illum('Scattered fire',e,(x,y,z),(1.,.179,.017),7.1)
s.world=bpy.data.worlds.new('Coastal dawn');s.world.use_nodes=True
t=s.world.node_tree
sky=node(t,'TexEnvironment',-731,14);sky.image=img('Gulf_dawn.hdr')
b=t.nodes['Background'];t.links.new(sky.outputs[0],b.inputs[0])
ray=node(t,'LightPath',-767,452)
a=node(t,'MixRGB',-359,441);a.inputs[1].default_value=(.716,.716,.716,1);a.inputs[2].default_value=(.921,.921,.921,1)
t.links.new(ray.outputs['Is Camera Ray'],a.inputs[0]);t.links.new(a.outputs[0],b.inputs[1])
def lens(name,eye,look,f):
    cam=obj(name,bpy.data.cameras.new(name));cam.location=eye;cam.data.clip_end=90000
    cam.data.lens=f;cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL'
    cam.rotation_euler=(Vector(look)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    return cam
s.camera=lens('01 | Lagoon • liftoff',(166,-712,14.6),(-6.,0,86.),73.)
lens('02 | Portrait • liftoff',(108,-614,11.),(-9,0,87.),209.)
lens('03 | Upper stage detail',(49.,-119,96.),(0,0,138.),64)
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=144
s.cycles.use_denoising=True;s.cycles.use_adaptive_sampling=True
s.cycles.adaptive_threshold=.012;s.cycles.adaptive_min_samples=12
s.cycles.max_bounces=6;s.cycles.volume_bounces=1;s.cycles.transparent_max_bounces=12
s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=3
s.cycles.volume_max_steps=488;s.cycles.volume_step_rate=1.15
s.cycles.sample_clamp_indirect=7.
s.render.resolution_x=3840;s.render.resolution_y=2160;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='16'
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=-.46
s.render.filepath='//Liftoff.png'
tree=bpy.data.node_groups.new('Optics | restrained halation','CompositorNodeTree')
s.compositing_node_group=tree
tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
layers=tree.nodes.new('CompositorNodeRLayers')
layers.location=(-404,0)
out=tree.nodes.new('NodeGroupOutput');out.location=(275,0)
g=tree.nodes.new('CompositorNodeGlare')
g.inputs['Type'].default_value='Fog Glow';g.inputs['Threshold'].default_value=2.66
g.inputs['Strength'].default_value=.167
g.inputs['Size'].default_value=.479
tree.links.new(layers.outputs['Image'],g.inputs['Image']);tree.links.new(g.outputs['Image'],out.inputs['Image'])
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.region_3d.view_perspective='CAMERA'
            space.clip_end=90000;space.overlay.show_overlays=False;space.shading.color_type='MATERIAL'
            space.shading.light='STUDIO';space.shading.show_cavity=True
            space.region_3d.view_camera_zoom=11.
if bpy.data.workspaces.get('Layout'):bpy.data.workspaces['Layout'].name='Starbase • Liftoff'
s['Art direction']='Across the lagoon, at first light. Static launch study in Cycles.'
bpy.context.view_layer.update()
print('Scene',len(s.objects),'objects',sum(len(o.data.polygons) for o in s.objects if o.type=='MESH'),'faces',flush=True)
print('Assets',[(a.name,a.size[:]) for a in bpy.data.images if a.packed_file],flush=True)
bpy.ops.file.pack_all()
for volume in bpy.data.volumes:
    print(volume.name,volume.packed_file is not None)
    volume.filepath='//'+volume.name+'.vdb'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Starbase.blend'),compress=True)
