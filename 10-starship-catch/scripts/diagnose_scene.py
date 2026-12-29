import bpy, os
from collections import Counter
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene
s.frame_set(313)
print('CAMERA',s.camera.name, 'loc',tuple(s.camera.location),'rot',tuple(s.camera.rotation_euler),'lens',s.camera.data.lens)
for name in ('Ship_42 | stainless pressure hull','Ship_42 | individual hexagonal heat tiles','Tower | 146 m lattice, platforms, ladders and cable trays'):
    o=bpy.data.objects.get(name)
    if o:
        print('OBJECT',name,'verts',len(o.data.vertices),'polys',len(o.data.polygons),'mats',[m.name for m in o.data.materials])
        print('MAT_COUNTS',Counter(p.material_index for p in o.data.polygons))
for name in ('Heat tile | charcoal','Heat tile | basalt','Ship | brushed stainless steel','Tower | weathered galvanized steel'):
    m=bpy.data.materials.get(name)
    if m:
        b=m.node_tree.nodes.get('Principled BSDF')
        print('MATERIAL',name,'base',tuple(b.inputs['Base Color'].default_value),'rough',b.inputs['Roughness'].default_value,'links',[(l.from_node.name,l.to_node.name) for l in m.node_tree.links])
        for n in m.node_tree.nodes:
            if n.type=='VALTORGB': print('RAMP',[(e.position,tuple(e.color)) for e in n.color_ramp.elements])
# First diagnostic: original sky, all volume objects removed from render.
for o in bpy.data.objects:
    if o.name.startswith(('Atmosphere |','Sky | thin cloud','Steam puff')):
        o.hide_render=True
p=bpy.context.preferences.addons['cycles'].preferences
p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=12;s.cycles.use_denoising=True
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.use_motion_blur=False
s.render.filepath=ROOT+'preview/diagnostic-no-volumes.png'
bpy.ops.render.render(write_still=True)
# Second diagnostic: simple world to identify whether the sky or geometry makes the band.
w=s.world;w.use_nodes=True;n=w.node_tree.nodes;n.clear();out=n.new('ShaderNodeOutputWorld');bg=n.new('ShaderNodeBackground');bg.inputs['Color'].default_value=(0.12,0.18,0.25,1);bg.inputs['Strength'].default_value=.5;w.node_tree.links.new(bg.outputs[0],out.inputs[0])
s.render.filepath=ROOT+'preview/diagnostic-simple-world.png'
bpy.ops.render.render(write_still=True)
print('DIAGNOSTICS_DONE')
