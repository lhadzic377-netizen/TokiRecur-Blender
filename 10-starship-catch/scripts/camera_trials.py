import bpy, sys
sys.path.insert(0,'/home/lukehadzic/starship-catch/scripts')
from scene_utils import look_at
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene;s.frame_set(313)
p=bpy.context.preferences.addons['cycles'].preferences;p.refresh_devices();p.compute_device_type='HIP';p.use_hiprt=True
for d in p.devices:d.use=d.type=='HIP'
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=14;s.cycles.use_denoising=True
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.use_motion_blur=False
cam=bpy.data.objects['CAM C | aerial arm height'];s.camera=cam
variants=[('current',(110,-170,130),38),('steel-side',(160,-90,130),38),('opposite',(-110,-170,130),38),('high-three-quarter',(145,-135,155),40)]
for name,loc,lens in variants:
    cam.location=loc;look_at(cam,(0,0,96));cam.data.lens=lens
    s.render.filepath=ROOT+'preview/camera-'+name+'.png'
    bpy.ops.render.render(write_still=True)
    print('CAMERA_TRIAL',name,flush=True)
print('CAMERA_TRIALS_DONE')
