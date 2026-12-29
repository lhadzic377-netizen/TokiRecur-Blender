import bpy, math
ROOT='/home/lukehadzic/starship-catch/preview/'
s=bpy.context.scene
for o in list(bpy.data.objects):bpy.data.objects.remove(o,do_unlink=True)
camd=bpy.data.cameras.new('cam');cam=bpy.data.objects.new('cam',camd);s.collection.objects.link(cam);s.camera=cam
cam.location=(110,-170,130);cam.rotation_euler=(__import__('mathutils').Vector((0,0,96))-cam.location).to_track_quat('-Z','Y').to_euler();camd.lens=38
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=2;s.cycles.use_denoising=False
s.render.resolution_x=320;s.render.resolution_y=180;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
w=bpy.data.worlds.new('minimal');w.use_nodes=True;s.world=w;n=w.node_tree.nodes;n.clear();l=w.node_tree.links
out=n.new('ShaderNodeOutputWorld');bg=n.new('ShaderNodeBackground');coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');mp=n.new('ShaderNodeMapRange');ramp=n.new('ShaderNodeValToRGB')
print('MAP_TYPE',mp.data_type,'RAMP_INPUTS',[(i.name,i.identifier) for i in ramp.inputs])
mp.inputs['From Min'].default_value=-1;mp.inputs['From Max'].default_value=1
ramp.color_ramp.elements[0].position=0;ramp.color_ramp.elements[0].color=(1,0,0,1)
ramp.color_ramp.elements[1].position=1;ramp.color_ramp.elements[1].color=(0,0,1,1)
e=ramp.color_ramp.elements.new(.5);e.color=(0,1,0,1)
l.new(coord.outputs['Normal'],sep.inputs[0]);l.new(sep.outputs['Z'],mp.inputs['Value']);l.new(mp.outputs['Result'],ramp.inputs['Fac']);l.new(ramp.outputs['Color'],bg.inputs['Color']);l.new(bg.outputs[0],out.inputs[0])
bg.inputs['Strength'].default_value=1
w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-minimal-rgb.png';bpy.ops.render.render(write_still=True)
# Same graph with Generated coordinates for comparison.
for link in list(sep.inputs[0].links):l.remove(link)
l.new(coord.outputs['Generated'],sep.inputs[0]);w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-minimal-generated.png';bpy.ops.render.render(write_still=True)
print('MINIMAL_DONE')
