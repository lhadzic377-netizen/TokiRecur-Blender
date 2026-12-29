import bpy
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(145)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=20;s.cycles.use_adaptive_sampling=False;s.cycles.use_denoising=True
s.cycles.use_volume_guiding=False;s.cycles.volume_biased=True;s.cycles.volume_step_rate=2;s.cycles.volume_max_steps=128
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=True
# Lower the emissive core and make the outer envelope strongly orange.
for name,strength,color in [('Exhaust | orange volumetric envelope',.5,(1,.008,.0005)),('Exhaust | white-hot volumetric core',.35,(1,.025,.001)),('Exhaust | shock diamond cores',2.0,(1,.20,.015)),('Exhaust | methane blue root',1.0,(.04,.12,1))]:
 m=bpy.data.materials.get(name)
 if not m:continue
 for n in m.node_tree.nodes:
  if n.type=='EMISSION':n.inputs['Strength'].default_value=strength;n.inputs['Color'].default_value=(*color,1)
  elif n.type=='PRINCIPLED_VOLUME':
   n.inputs['Emission Color'].default_value=(*color,1)
   for link in n.inputs['Emission Strength'].links:
    if link.from_node.type=='MATH':link.from_node.inputs[1].default_value=strength
print('VIEW_TRANSFORMS',s.view_settings.bl_rna.properties['view_transform'].enum_items.keys(),flush=True)
for transform in ('AgX','Standard','Khronos PBR Neutral'):
 try:
  s.view_settings.view_transform=transform
  s.view_settings.look='None'
  s.view_settings.exposure=-.35
  s.render.filepath=ROOT+'preview/transform-'+transform.replace(' ','-')+'.png'
  bpy.ops.render.render(write_still=True)
  print('TRANSFORM',transform,flush=True)
 except Exception as e:print('TRANSFORM_ERROR',transform,e,flush=True)
