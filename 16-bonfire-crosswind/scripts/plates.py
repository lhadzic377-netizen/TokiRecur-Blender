"""Exploit linear light transport for a locked camera. Cache a Cycles pass per lamp."""
import sys,time,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wood import *
sc=bpy.context.scene
assert sc.name=='Crosswind'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='HIP'
devs=prefs.get_devices_for_type('HIP')
for dev in devs:dev.use=dev.type=='HIP'
assert any(dev.use for dev in devs)
print('Cycles lighting', [dev.name for dev in devs if dev.use],flush=True)
sc.cycles.device='GPU'
target=TMP/'basis'
target.mkdir(exist_ok=True)
sc.compositing_node_group=None
sc.render.use_compositing=False
sc.objects['Plume'].hide_render=True
sc.objects['Lifted embers'].hide_render=True
sc.render.dither_intensity=0
sc.view_settings.look='None'
sc.view_settings.view_transform='Raw'
sc.render.image_settings.file_format='HDR'
sc.frame_set(1)
lights=sorted([o for o in sc.objects if o.type=='LIGHT'],key=lambda o:o.name)
for light in lights:
    light.data.animation_data_clear()
    light.data.energy=0

def save(name,spp):
    sc.cycles.samples=spp
    sc.render.filepath=str(target/name)
    t=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print(name,time.monotonic()-t,flush=True)

arg=sys.argv[sys.argv.index('--')+1:]
if 'depth' in arg:
    v=bpy.data.materials.new('Linear camera Z')
    v.use_nodes=True
    nt=v.node_tree
    nt.nodes.clear()
    z=nt.nodes.new('ShaderNodeCameraData')
    mul=nt.nodes.new('ShaderNodeMath')
    mul.operation='MULTIPLY'
    mul.inputs[1].default_value=1/16
    nt.links.new(z.outputs['View Z Depth'],mul.inputs[0])
    em=nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mul.outputs[0],em.inputs[0])
    nt.links.new(em.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    bpy.context.view_layer.material_override=v
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_depth='16'
    sc.camera.data.dof.use_dof=False
    sc.cycles.use_denoising=False
    sc.cycles.filter_width=.35
    sc.render.film_transparent=True
    save('depth.png',2)
else:
    if 'unlit' in arg:save('unlit.hdr',64)
    sc.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=0.
    for m in bpy.data.materials:
        if not m.node_tree:continue
        for n in m.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                e=n.inputs['Emission Strength']
                for link in list(e.links):m.node_tree.links.remove(link)
                e.default_value=0.
    for i,o in enumerate(lights):
        if str(i) not in arg and 'all' not in arg:continue
        o.data.energy=50.
        save(f'{i:02d}.hdr',36)
        o.data.energy=0.
