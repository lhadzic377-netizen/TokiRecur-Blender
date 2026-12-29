import bpy,time
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(145)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=8;s.cycles.use_adaptive_sampling=False;s.cycles.use_denoising=True
s.render.resolution_x=320;s.render.resolution_y=180;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=False

def render(name):
 t=time.time();s.render.filepath=ROOT+'preview/perf2-'+name+'.png';bpy.ops.render.render(write_still=True);print('PERF2',name,round(time.time()-t,3),flush=True)
render('baseline')
s.cycles.use_volume_guiding=False
render('no-guiding')
s.cycles.volume_biased=True
s.cycles.volume_step_rate=2.0;s.cycles.volume_max_steps=128
render('biased')
# Replace both plume materials with a simple homogeneous volume for a lower-bound timing test.
from scene_utils import volume
for name,color,density,ec,es in [('Exhaust | orange volumetric envelope',(1,.08,.006),.5,(1,.035,.002),1.2),('Exhaust | white-hot volumetric core',(1,.38,.055),.8,(1,.18,.012),3.0)]:
 old=bpy.data.materials.get(name)
 new=volume(name+' simple',color,density,ec,es,.05)
 for o in bpy.data.objects:
  if o.type=='MESH':
   for i,m in enumerate(o.data.materials):
    if m==old:o.data.materials[i]=new
render('homogeneous')
print('PERF2_DONE')
