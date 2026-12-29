import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fx import *

def drive(ob,channel,expr,index=-1):
    ob.driver_add(channel,index).driver.expression=expr

def sky():
    w=sc.world=bpy.data.worlds.new('Nocturne')
    w.use_nodes=True
    g=Graph(w.node_tree)
    coord=g.node('ShaderNodeTexCoord')
    p=coord.outputs['Window']
    d=g.vec(p,(.496,.579,0),'SUBTRACT')
    d=g.vec(d,(1.37,.93,0))
    r=g.node('ShaderNodeVectorMath',{0:d},operation='LENGTH').outputs['Value']
    n=g.noise(g.vec(p,(2.1,2.8,0)),2.25,7)
    tone=g.op('ADD',r,g.map(n,.22,.8,-.21,.19))
    rgb=g.ramp(tone,[(.0,(.029,.108,.241)),(.8,(.00055,.0014,.006)),(.32,(.008,.031,.102)),(.58,(.0015,.005,.028))])
    out=g.node('ShaderNodeOutputWorld')
    surface(g,out,g.node('ShaderNodeBackground',{'Color':rgb,'Strength':.83}))
    w.cycles.sampling_method='NONE'

def stage_floor(stage):
    g,out=material('Obsidian',(.017,.035,.08))
    p=g.node('ShaderNodeTexCoord').outputs['Object']
    dist=g.node('ShaderNodeVectorMath',{0:p},operation='LENGTH').outputs['Value']
    ripple=g.noise(g.vec(p,(.22,1,1)),.116,5)
    micro=g.noise(p,.28)
    normal=g.node('ShaderNodeBump',{'Height':ripple,'Distance':.00097,'Strength':.37}).outputs[0]
    bs=g.node('ShaderNodeBsdfPrincipled',{'Base Color':(.095,.17,.32,1),'Metallic':.94,'Roughness':g.map(micro,.22,.77,.045,.23),'Normal':normal,
          'Emission Color':(.023,.12,.30,1),'Emission Strength':g.mul(g.map(dist,0,440,.28,0),g.map(ripple,.3,.71,.36,1))})
    surf=g.node('ShaderNodeMixShader',{0:g.map(dist,230,790,0,1),1:bs.outputs[0],2:g.node('ShaderNodeBsdfTransparent').outputs[0]})
    surface(g,out,surf)
    return mesh('F01    •    Blackwater',[(-850,-850,0),(850,-850,0),(850,850,0),(-850,850,0)],[(0,1,2,3)],['Obsidian'],stage)

def camera():
    c=bpy.data.cameras.new('Portrait   /   85')
    o=sc.camera=put(bpy.data.objects.new('Astra   /   Camera',c))
    o.location=(0,-5.96,1.15)
    target=V((0,0,234*U))
    o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
    c.lens=85
    c.dof.use_dof=True
    c.dof.aperture_fstop=4.5
    c.dof.focus_distance=5.978

def haze(stage):
    g,out=material('Scattering',(.1,.2,.4))
    surface(g,out,g.node('ShaderNodeVolumeScatter',{'Color':(.42,.64,1,1),'Density':.065,'Anisotropy':.48}),'Volume')
    ob=solid('F02    •    Rain haze',[[(-960,y,-10),(960,y,-10),(960,y,820),(-960,y,820)] for y in [110,655]],['Scattering'],'Scattering',stage,0)
    ob.display_type='WIRE'
    ob.hide_set(True)

def lights(floor,prop):
    fog=bpy.data.collections.new('Shafts   /   Scattering only')
    fog.objects.link(sc.objects['F02    •    Rain haze'])
    ex=bpy.data.collections.new('Above water')
    ex.objects.link(floor)
    ex.collection_objects[0].light_linking.link_state='EXCLUDE'
    def beam(name,loc,aim,power,color,width,height=0,spot=False,flag=True):
        light=bpy.data.lights.new(name,'SPOT' if spot else 'AREA')
        light.energy=power
        light.color=color
        if spot:
            light.spot_size=radians(width)
            light.spot_blend=.83
            light.shadow_soft_size=.024
        else:
            light.shape='RECTANGLE'
            light.size=width
            light.size_y=height or width
        ob=put(bpy.data.objects.new(name,light))
        ob.location=loc
        ob.rotation_euler=(V(aim)-V(loc)).to_track_quat('-Z','Y').to_euler()
        if flag: ob.light_linking.receiver_collection=fog if spot else ex
    mid=(0,0,.73)
    beam('Softbox   /   Pearl',(-1.42,-1.96,2.63),mid,82,(1,.89,.76),2.12,1.32)
    beam('Strip   /   Amber',(.87,-1.47,.63),mid,17,(1,.64,.39),.45,1.9)
    beam('Strip   /   Ice',(-1.15,.64,1.67),mid,44,(.06,.32,1),.45,1.86)
    beam('Strip   /   Arctic',(1.4,.23,1.45),mid,36,(.15,.53,1),.6,1.42)
    beam('Crown',(.43,-.36,2.45),mid,25,(.59,.8,1),1.22,.62)
    beam('Bounce',(-.22,-2.16,.24),mid,14,(.48,.69,1),1.04,.28)
    beam('Aurora',(.95,1.24,2.25),(-.35,.24,.24),1420,(.035,.23,1),17,spot=True)
    beam('Distant rain',(-1.01,1.44,2.5),(-.41,.23,.21),820,(.10,.36,1),14,spot=True)
    beam('Pool',(.4,.6,1.4),(0,0,0),19,(.08,.39,1),46,spot=True,flag=False)
    for i,p in enumerate([(-68,0,-12),(76,0,9)]):
        light=bpy.data.lights.new('Corona','POINT')
        light.color=(.018,.31,1)
        light.shadow_soft_size=.105
        o=put(bpy.data.objects.new('Corona',light),prop)
        o.location=p
        drive(light,'energy',f'1.7+0.55*cos(2*pi*(frame-1)*10/240+{i})')

def grade():
    tree=sc.compositing_node_group=bpy.data.node_groups.new('Astra   /   Halation','CompositorNodeTree')
    tree.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    g=Graph(tree)
    image=g.node('CompositorNodeRLayers').outputs['Image']
    for kind,size,power,threshold in [('Fog Glow',.34,1.05,1.55),('Bloom',.64,.68,1.95)]:
        glare=g.node('CompositorNodeGlare',{'Image':image,'Type':kind,'Quality':'High','Size':size,'Strength':power,'Threshold':threshold})
        glare.inputs['Tint'].default_value=(.21,.55,1,1)
        image=glare.outputs[0]
    g.finish(g.node('NodeGroupOutput',{0:image}))

def build():
    assert bpy.app.background and not bpy.data.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global sc
    sc=bpy.context.scene
    sc.name='ASTRA   |   Stormbreaker'
    sc.render.engine='CYCLES'
    sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage=1920,1080,100
    sc.render.fps=30
    sc.frame_start,sc.frame_end=1,N
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.quality=98
    sc.render.filepath='//frames/astra_####'
    sc.render.use_persistent_data=True
    c=sc.cycles
    c.samples=40
    c.adaptive_threshold=.035
    c.adaptive_min_samples=8
    c.max_bounces=4
    c.volume_bounces=0
    c.volume_biased=True
    c.diffuse_bounces=1
    c.glossy_bounces=2
    c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE'
    c.sample_clamp_indirect=4
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    stage=empty('ASTRA   /   World')
    stage.scale=(U,)*3
    spindle=empty('360°   /   8s',stage)
    drive(spindle,'rotation_euler','2*pi*(frame-1)/240',2)
    prop=empty('Stormbreaker   /   Hero',spindle)
    prop.location=HEAD
    prop.rotation_euler=TILT.to_euler()
    materials()
    blade(prop)
    detail(*handle(prop))
    particles(stage)
    lightning(stage)
    sky()
    camera()
    floor=stage_floor(stage)
    haze(stage)
    lights(floor,prop)
    grade()
    sc.frame_set(1)
    bpy.context.view_layer.update()
    bpy.context.window.workspace.name='Astra'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=14
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.color_type='MATERIAL'
            space.shading.show_cavity=True
            space.shading.background_type='VIEWPORT'
            space.shading.background_color=(.01,.02,.055)
    for f in [1,61,121,181,241]:
        sc.frame_set(f)
        print(f,tuple(round(x,4) for x in prop.matrix_world.translation),sc.statistics(bpy.context.view_layer))
    sc.frame_set(1)
    dest=ROOT/sys.argv[-1]
    assert dest.parent==ROOT and dest.suffix=='.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)

if __name__=='__main__': build()
