import bpy,time,os
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(145)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=8;s.cycles.use_adaptive_sampling=False;s.cycles.use_denoising=True
s.render.resolution_x=320;s.render.resolution_y=180;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=False
print('VOLUME_PROPS',[(k,str(getattr(s.cycles,k,None))) for k in s.cycles.bl_rna.properties.keys() if 'volume' in k],flush=True)
def render(name):
 t=time.time();s.render.filepath=ROOT+'preview/perf-'+name+'.png';bpy.ops.render.render(write_still=True);print('PERF',name,round(time.time()-t,3),flush=True)
render('baseline')
for k,v in [('volume_step_rate',4.0),('volume_max_steps',64),('volume_bounces',1)]:
 if hasattr(s.cycles,k):setattr(s.cycles,k,v)
render('steps64')
# Remove procedural noise from the two flame densities, retaining radial falloff.
for name in ('Exhaust | orange volumetric envelope','Exhaust | white-hot volumetric core'):
 m=bpy.data.materials.get(name)
 if not m:continue
 n=m.node_tree.nodes;l=m.node_tree.links
 vol=next(x for x in n if x.type=='PRINCIPLED_VOLUME')
 for link in list(vol.inputs['Density'].links):l.remove(link)
 # Find the falloff map range by its links to the old density multiplier.
 falloff=next((x for x in n if x.type=='MAP_RANGE' and abs(x.inputs['From Max'].default_value-.56)<.001),None)
 if falloff:l.new(falloff.outputs['Result'],vol.inputs['Density'])
render('falloff-only')
# Hide the inner volumes to measure their share of the cost.
for o in bpy.data.objects:
 if 'inner volume' in o.name:o.hide_render=True
render('outer-only')
print('PERF_DONE')
