import bpy, sys, os
sys.path.insert(0,'/home/lukehadzic/starship-catch/scripts')
from scene_utils import area_light
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(313)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=16;s.cycles.use_denoising=True
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=False

def render(name):
    s.render.filepath=ROOT+'preview/'+name+'.png'
    bpy.ops.render.render(write_still=True)
    print('TRIAL',name,flush=True)

def world_strength(v):
    for n in s.world.node_tree.nodes:
        if n.type=='BACKGROUND':n.inputs['Strength'].default_value=v

def light_energy(mult):
    for o in bpy.data.objects:
        if o.type=='LIGHT' and (o.name.startswith('Softbox') or o.name.startswith('Sun |')):
            if not hasattr(o,'_trial_base'):o['_trial_base']=o.data.energy
            o.data.energy=o['_trial_base']*mult

world_strength(1.15);light_energy(2.5);s.view_settings.exposure=.35
render('trial-1-brighter')
# A large frontal reflection card gives the stainless and tile edges a readable shape.
col=bpy.data.collections.get('05 LIGHTING | golden hour and atmosphere')
card=area_light('Trial | frontal reflection card',(0,-110,105),(0,0,90),(0.72,0.82,1.0),180000,80,col)
world_strength(1.35);s.view_settings.exposure=.55
render('trial-2-reflection')
# Tame the emissive plume and soften the metallic response.
for name,strength in [('Exhaust | shock diamond cores',7.0),('Exhaust | methane blue root',4.0)]:
    m=bpy.data.materials.get(name)
    if m:
        for n in m.node_tree.nodes:
            if n.type=='EMISSION':n.inputs['Strength'].default_value=strength
for name,strength in [('Exhaust | orange volumetric envelope',1.2),('Exhaust | white-hot volumetric core',3.0)]:
    m=bpy.data.materials.get(name)
    if m:
        for n in m.node_tree.nodes:
            if n.type=='PRINCIPLED_VOLUME':n.inputs['Emission Strength'].default_value=strength
for name,metal in [('Ship | brushed stainless steel',.72),('Tower | weathered galvanized steel',.62)]:
    m=bpy.data.materials.get(name)
    if m:m.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=metal
for o in bpy.data.objects:
    if o.name.startswith('Sky | thin cloud'):o.hide_render=True
world_strength(1.0);s.view_settings.exposure=.35
render('trial-3-balanced')
print('TRIALS_DONE')
