import bpy
ROOT='/home/lukehadzic/starship-catch/preview/'
s=bpy.context.scene;w=s.world;n=w.node_tree.nodes;l=w.node_tree.links
for node in n:
    if node.type in {'MIX_RGB','MATH','MAP_RANGE'}:
        print('SOCKETS',node.name,[(i.name,i.identifier,str(i.default_value)) for i in node.inputs])
for o in bpy.data.objects:o.hide_render=True
s.frame_set(313);s.render.resolution_x=320;s.render.resolution_y=180;s.render.resolution_percentage=100
s.cycles.samples=2;s.cycles.use_denoising=False;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
bg=next(x for x in n if x.type=='BACKGROUND');ramp=next(x for x in n if x.type=='VALTORGB');mix=next(x for x in n if x.name=='Mix (Legacy)');cloud=next(x for x in n if x.name=='Mix (Legacy).001')
# Direct gradient only.
for link in list(bg.inputs['Color'].links):l.remove(link)
l.new(ramp.outputs['Color'],bg.inputs['Color'])
w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-gradient-only.png';bpy.ops.render.render(write_still=True)
# Gradient plus sun glow, with cloud mix removed.
for link in list(bg.inputs['Color'].links):l.remove(link)
l.new(mix.outputs['Color'],bg.inputs['Color'])
w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-glow-only.png';bpy.ops.render.render(write_still=True)
# Full graph, but force cloud factor to zero to verify the cloud mask is the culprit.
for link in list(bg.inputs['Color'].links):l.remove(link)
l.new(cloud.outputs['Color'],bg.inputs['Color'])
for link in list(cloud.inputs[0].links):l.remove(link)
cloud.inputs[0].default_value=0
w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-cloud-zero.png';bpy.ops.render.render(write_still=True)
# Solid red control, with an explicit update.
for link in list(bg.inputs['Color'].links):l.remove(link)
bg.inputs['Color'].default_value=(1,0,0,1)
w.update_tag();bpy.context.view_layer.update()
s.render.filepath=ROOT+'world-red-control.png';bpy.ops.render.render(write_still=True)
print('WORLD_ISOLATE_DONE')
