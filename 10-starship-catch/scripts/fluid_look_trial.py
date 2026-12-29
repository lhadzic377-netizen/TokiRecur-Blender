import bpy
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(240)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=20;s.cycles.use_adaptive_sampling=False;s.cycles.use_denoising=True
s.cycles.use_volume_guiding=False;s.cycles.volume_biased=True;s.cycles.volume_step_rate=2;s.cycles.volume_max_steps=128
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=True
m=bpy.data.materials.get('Fluid | simulated steam density and color');n=m.node_tree.nodes;l=m.node_tree.links
vol=next(x for x in n if x.type=='PRINCIPLED_VOLUME')
for link in list(vol.inputs['Color'].links):l.remove(link)
vol.inputs['Color'].default_value=(.62,.66,.70,1)
# Insert a density multiplier after the fluid density attribute.
density_source=vol.inputs['Density'].links[0].from_socket
for link in list(vol.inputs['Density'].links):l.remove(link)
mult=n.new('ShaderNodeMath');mult.operation='MULTIPLY';l.new(density_source,mult.inputs[0]);l.new(mult.outputs[0],vol.inputs['Density'])
for name,density,emission in [('light',1.0,0.0),('soft',.35,0.0),('lifted',.35,.08)]:
 mult.inputs[1].default_value=density
 vol.inputs['Emission Color'].default_value=(.32,.36,.40,1)
 vol.inputs['Emission Strength'].default_value=emission
 s.render.filepath=ROOT+'preview/fluid-'+name+'.png';bpy.ops.render.render(write_still=True);print('FLUID_LOOK',name,flush=True)
print('FLUID_LOOK_DONE')
