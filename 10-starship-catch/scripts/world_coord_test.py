import bpy, math, os
ROOT='/home/lukehadzic/starship-catch/preview/'
s=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
cam_data=bpy.data.cameras.new('testcam');cam=bpy.data.objects.new('testcam',cam_data);s.collection.objects.link(cam);s.camera=cam
cam.location=(0,0,0);cam_data.lens=18
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=1;s.cycles.use_denoising=False
s.render.resolution_x=64;s.render.resolution_y=64;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
for output in ('Normal','Generated','Object'):
    w=bpy.data.worlds.new('test-'+output);w.use_nodes=True;s.world=w
    n=w.node_tree.nodes;n.clear();l=w.node_tree.links
    out=n.new('ShaderNodeOutputWorld');bg=n.new('ShaderNodeBackground');coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');mp=n.new('ShaderNodeMapRange');comb=n.new('ShaderNodeCombineXYZ')
    mp.inputs['From Min'].default_value=-1;mp.inputs['From Max'].default_value=1;mp.inputs['To Min'].default_value=0;mp.inputs['To Max'].default_value=1
    l.new(coord.outputs[output],sep.inputs[0]);l.new(sep.outputs['Z'],mp.inputs['Value'])
    for socket in comb.inputs:l.new(mp.outputs['Result'],socket)
    l.new(comb.outputs[0],bg.inputs['Color']);l.new(bg.outputs[0],out.inputs[0])
    for label,rot in [('down',(0,0,0)),('horizon',(math.pi/2,0,0)),('up',(math.pi,0,0))]:
        cam.rotation_euler=rot
        s.render.filepath=ROOT+'coord-'+output+'-'+label+'.png'
        bpy.ops.render.render(write_still=True)
print('COORD_TEST_DONE')
