import bpy, os
ROOT='/home/lukehadzic/starship-catch/'
s=bpy.context.scene
w=s.world
print('WORLD',w.name)
for n in w.node_tree.nodes:
    print('NODE',n.name,n.type)
    if n.type=='MAP_RANGE':print(' MAP',[(i.name,str(i.default_value)) for i in n.inputs])
    if n.type=='VALTORGB':print(' RAMP',[(e.position,tuple(e.color)) for e in n.color_ramp.elements])
for l in w.node_tree.links:print('LINK',l.from_node.name,l.from_socket.name,'->',l.to_node.name,l.to_socket.name)
for o in bpy.data.objects:o.hide_render=True
s.frame_set(313)
s.render.resolution_x=640;s.render.resolution_y=360;s.render.resolution_percentage=100
s.cycles.samples=4;s.cycles.use_denoising=False;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.filepath=ROOT+'preview/world-only.png';bpy.ops.render.render(write_still=True)
print('WORLD_ONLY_DONE')
