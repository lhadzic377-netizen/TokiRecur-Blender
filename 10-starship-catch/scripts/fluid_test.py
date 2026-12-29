import bpy, os, time, shutil
ROOT='/home/lukehadzic/starship-catch/cache/fluid-test-full/'
os.makedirs(ROOT,exist_ok=True)
for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
scene=bpy.context.scene;scene.frame_start=1;scene.frame_end=24;scene.render.fps=24
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,0,8))
domain=bpy.context.object;domain.name='Fluid test domain';domain.scale=(10,10,8)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
mod=domain.modifiers.new('Fluid','FLUID');mod.fluid_type='DOMAIN';ds=mod.domain_settings
ds.domain_type='GAS';ds.resolution_max=16;ds.cache_frame_start=1;ds.cache_frame_end=24;ds.cache_directory=ROOT;ds.cache_type='ALL'
ds.use_noise=True;ds.noise_scale=2;ds.noise_strength=1.0;ds.use_adaptive_domain=True;ds.adapt_threshold=.05
bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=(0,0,2))
flow=bpy.context.object;flow.name='Fluid test inflow'
fm=flow.modifiers.new('Fluid','FLUID');fm.fluid_type='FLOW';fs=fm.flow_settings
fs.flow_type='SMOKE';fs.flow_behavior='INFLOW';fs.volume_density=1.0;fs.surface_distance=1.0
fs.use_initial_velocity=True;fs.velocity_coord=(0,0,3)
for o in bpy.context.selected_objects:o.select_set(False)
domain.select_set(True);bpy.context.view_layer.objects.active=domain
print('FLUID_RANGE',scene.frame_start,scene.frame_end,scene.frame_current,ds.cache_frame_start,ds.cache_frame_end,ds.cache_frame_pause_data,ds.cache_type,ds.cache_resumable,flush=True)
print('FLUID_TEST_START',flush=True);t=time.time()
bpy.ops.fluid.bake_all()
print('FLUID_AFTER',scene.frame_current,ds.cache_frame_start,ds.cache_frame_end,ds.has_cache_baked_data,flush=True)
print('FLUID_TEST_DONE',round(time.time()-t,3),flush=True)
files=[]
for base,dirs,names in os.walk(ROOT):
 for name in names:files.append(os.path.join(base,name))
print('FLUID_FILES',len(files),sum(os.path.getsize(f) for f in files),flush=True)
