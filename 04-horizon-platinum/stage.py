from pathlib import Path
import bpy, numpy as np,json
from mathutils import Matrix,Vector
from math import pi
import sys
P=Path(__file__).parent
sys.path.insert(0,str(P))
from staging import assets,cuts,titles,N,fps,vessel,rotation,archive
S=bpy.context.scene
assert bpy.app.background and S.name=='HORIZON | Ocean stage' and not (P/'Platinum.blend').exists()
def group(name,scene=True):
    c=bpy.data.collections.new(name)
    if scene:S.collection.children.link(c)
    return c
def obj(c,name,data):
    o=bpy.data.objects.new(name,data)
    c.objects.link(o)
    return o
def mat(name,color,m=.23,r=.42):
    material=bpy.data.materials.new(name);material.use_nodes=True
    material.diffuse_color=(*color,1)
    b=material.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*color,1);b.inputs['Roughness'].default_value=r;b.inputs['Metallic'].default_value=m
    return material
def key(o,mats):
    o.rotation_mode='QUATERNION'
    prev=None
    for n,m in enumerate(mats,1):
        a=Matrix(m);q=a.to_quaternion()
        if prev:q.make_compatible(prev)
        prev=q.copy()
        o.rotation_quaternion=q;o.location=a.translation
        for label in ('location','rotation_quaternion'):o.keyframe_insert(data_path=label,frame=n)
    o.scale=Matrix(mats[0]).to_scale()
library={idx:bpy.data.collections['Horizon model | '+assets[idx]] for idx in [0,1,2,3,4,7,9]}
for c in list(S.collection.children):
    bpy.data.batch_remove(list(c.objects))
    bpy.data.collections.remove(c)
for sc in list(bpy.data.scenes):
    if sc!=S:bpy.data.scenes.remove(sc)
with bpy.data.libraries.load(str(archive),link=False) as (source,dest):
    dest.collections=sorted([name for name in source.collections if name[:2] in ['01','02','03','04','05']])
for idx,g in zip([6,8,10,11,12],dest.collections):
    assert assets[idx] in g.name
    root=next(o for o in g.objects if o.type=='EMPTY')
    root.location=(0,0,0)
    g.name='Platinum | '+assets[idx]
    library[idx]=g
assert len(library)==12
S.name='PLATINUM | Ocean stage'
S.timeline_markers.clear()
S.frame_start=1;S.frame_end=N;S.render.fps=fps
S.render.filepath='//cache/sea_'
for t,name in zip(cuts,titles):S.timeline_markers.new(name,frame=t*fps+1)
S.world=bpy.data.worlds.new('Open ocean | daylight')
S.world.use_nodes=True
tree=S.world.node_tree
sky=tree.nodes.new('ShaderNodeTexSky');sky.sun_elevation=.411
tree.links.new(sky.outputs[0],tree.nodes['Background'].inputs[0]);tree.nodes['Background'].inputs[1].default_value=.26
fleet=group('01 | USS Gerald R. Ford • 78')
deck=group('02 | Parked aircraft')
jets=group('03 | Nine-ship chevron')
escort=group('04 | Spirit and helicopters')
sea=group('05 | Ocean and daylight')
cameras=group('06 | Photography')
materials={}
def assemble(index):
    name=assets[index]
    data=np.load(P/'cache'/(name+'.npz'))
    coords=data['v'];faces=data['i']
    entries=json.loads((P/'cache'/(name+'.json')).read_text())
    target=fleet if index==5 else group('Horizon model | '+name,False)
    for tag,c,k,start,end in entries:
        sub=coords[start:end]
        fs=faces[(faces[:,0]>=start)&(faces[:,0]<end)]-start
        assert fs.min()>=0 and fs.max()<len(sub)
        me=bpy.data.meshes.new('Ford | '+tag)
        me.from_pydata(sub[:,:3].tolist(),[],fs.tolist());me.update()
        if (c,k) not in materials:
            m=mat(tag+' • '+c,sub[0,8:11])
            if k==16:
                im=bpy.data.images.load(str(P/'FlightDeck.png'));im.pack()
                nd=m.node_tree;texture=nd.nodes.new('ShaderNodeTexImage');texture.image=im;texture.location=(-459,241)
                b=nd.nodes.get('Principled BSDF')
                nd.links.new(texture.outputs[0],b.inputs[0]);b.inputs['Roughness'].default_value=.774
            materials[c,k]=m
        me.materials.append(materials[c,k])
        if k==16:
            uv=me.uv_layers.new(name='Deck finish')
            uv.data.foreach_set('uv',np.asarray(sub[fs.ravel(),6:8],dtype='f').ravel())
        o=obj(target,tag,me)
        if k==17:
            o.shape_key_add(name='Rest')
            flutter=o.shape_key_add(name='Wind')
            for v in flutter.data:v.co.y+=max(0.,(-v.co.x-55.)*.107)
            for n in range(1,N+1,11):
                flutter.value=.5+.5*np.sin(n*.141);flutter.keyframe_insert(data_path='value',frame=n)
    return target
assemble(5)
motion=np.load(P/'cache/motion.npy')
roles=json.loads((P/'cache/roles.json').read_text())
ship=obj(fleet,'CVN 78 | Showcase hull',None)
for o in list(fleet.objects):
    if o!=ship:o.parent=ship
world=np.stack([vessel(n/fps) for n in range(N)])
key(ship,world)
for j,(idx,name) in enumerate(roles):
    if j==0:continue
    parked=name.startswith('Parked')
    o=obj(deck if parked else jets if name.startswith('Chevron') else escort,name,None)
    o.instance_type='COLLECTION';o.instance_collection=library[idx]
    o.empty_display_size=.714
    if parked:
        o.parent=ship
        o.matrix_basis=Matrix(motion[0,j])
    else:key(o,world@motion[:,j])
camera=obj(cameras,'Showcase | 7 camera moves',bpy.data.cameras.new('Horizon • film lens'))
camera.data.clip_start=.25;camera.data.clip_end=180000;camera.data.sensor_fit='HORIZONTAL'
S.camera=camera
key(camera,world@np.linalg.inv(np.load(P/'cache/views.npy')))
for n,f in enumerate(np.load(P/'cache/lens.npy'),1):
    camera.data.lens=float(f)*36.
    camera.data.keyframe_insert(data_path='lens',frame=n)
light=obj(sea,'Low sun',bpy.data.lights.new('Open sea key','SUN'))
light.rotation_euler=Vector([.64,-.716,-.417]).to_track_quat('-Z','Y').to_euler()
light.data.energy=4.2;light.data.angle=.038;light.data.color=(1,.761,.51)
body=mat('Deep blue ocean',(.009,.067,.115),.25,.236)
nt=body.node_tree
b=nt.nodes.get('Principled BSDF')
b.inputs['Coat Weight'].default_value=.44
coord=nt.nodes.new('ShaderNodeTexCoord');coord.location=(-1079,130)
noise=nt.nodes.new('ShaderNodeTexNoise');noise.location=(-709,160)
noise.noise_dimensions='4D';noise.inputs['Scale'].default_value=.739;noise.inputs['Detail'].default_value=5.32
noise.inputs['W'].default_value=0;noise.inputs['W'].keyframe_insert(data_path='default_value',frame=1)
noise.inputs['W'].default_value=18;noise.inputs['W'].keyframe_insert(data_path='default_value',frame=N)
nt.links.new(coord.outputs['Object'],noise.inputs['Vector'])
bump=nt.nodes.new('ShaderNodeBump');bump.location=(-326,133);bump.inputs['Distance'].default_value=.38
nt.links.new(noise.outputs[0],bump.inputs['Height']);nt.links.new(bump.outputs[0],b.inputs['Normal'])
me=bpy.data.meshes.new('Water')
me.from_pydata([(-65000,-65000,-.34),(65000,-65000,-.34),(65000,65000,-.34),(-65000,65000,-.34)],[],[(0,1,2,3)])
me.materials.append(body)
water=obj(sea,'Ocean • far surface',me)
grid=bpy.data.meshes.new('Swells');grid.materials.append(body)
surf=obj(sea,'Ocean • animated waves',grid)
o=surf.modifiers.new('Ocean swell','OCEAN')
o.resolution=12;o.viewport_resolution=9;o.spatial_size=460;o.repeat_x=3;o.repeat_y=3;o.wave_scale=.231;o.choppiness=.88
o.time=1.;o.keyframe_insert(data_path='time',frame=1)
o.time=43.;o.keyframe_insert(data_path='time',frame=N)
S.render.resolution_x=3840;S.render.resolution_y=2160;S.render.resolution_percentage=100
S.frame_set(961)
S['Production']='The shaded film uses the external GPU water, reflection, atmospheric and wake pass. The Blender ocean modifier is the editable working surface.'
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active;space.clip_end=180000;space.overlay.show_overlays=False
        space.region_3d.view_perspective='CAMERA';space.shading.color_type='MATERIAL'
print('Set',len(S.objects),'objects,',len(jets.objects),'in chevron,',len(deck.objects),'parked')
print('Saved stage',S.name)
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Platinum.blend'),compress=True)
