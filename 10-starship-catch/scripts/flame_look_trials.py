import bpy,time
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(145)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=20;s.cycles.use_adaptive_sampling=False;s.cycles.use_denoising=True
s.cycles.use_volume_guiding=False;s.cycles.volume_biased=True;s.cycles.volume_step_rate=2;s.cycles.volume_max_steps=128
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=True

def set_emission(name,strength,color=None):
 m=bpy.data.materials.get(name)
 if not m:return
 for n in m.node_tree.nodes:
  if n.type=='EMISSION':
   n.inputs['Strength'].default_value=strength
   if color is not None:n.inputs['Color'].default_value=(*color,1)
  elif n.type=='PRINCIPLED_VOLUME':
   # The emission multiplier's second input holds the authored strength.
   for link in list(n.inputs['Emission Strength'].links):
    source=link.from_node
    if source.type=='MATH':source.inputs[1].default_value=strength
   if color is not None:n.inputs['Emission Color'].default_value=(*color,1)

def render(name):
 s.render.filepath=ROOT+'preview/flame-'+name+'.png';bpy.ops.render.render(write_still=True);print('FLAME_LOOK',name,flush=True)
render('current')
set_emission('Exhaust | orange volumetric envelope',.45,(1,.012,.001))
set_emission('Exhaust | white-hot volumetric core',1.2,(1,.08,.004))
set_emission('Exhaust | shock diamond cores',3.0,(1,.28,.025))
set_emission('Exhaust | methane blue root',2.0,(.06,.16,1))
render('lower')
set_emission('Exhaust | orange volumetric envelope',.22,(1,.004,.0002))
set_emission('Exhaust | white-hot volumetric core',.65,(1,.035,.001))
set_emission('Exhaust | shock diamond cores',1.8,(1,.18,.012))
render('orange')
print('FLAME_LOOK_DONE')
