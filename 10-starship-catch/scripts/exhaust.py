import bpy
from scene_utils import lathe


def distortion(parent, col, index):
    mat = bpy.data.materials.new('Exhaust | thermal refraction')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    node = tree.nodes.new
    wire = tree.links.new
    mix = node('ShaderNodeMixShader')
    refract = node('ShaderNodeBsdfRefraction')
    refract.inputs['IOR'].default_value = 1.002
    refract.inputs['Roughness'].default_value = .0
    noise = node('ShaderNodeTexNoise')
    noise.noise_dimensions = '4D'
    noise.inputs['Scale'].default_value = 13
    for frame in (1,480):
        noise.inputs['W'].default_value = frame*.095+index
        noise.inputs['W'].keyframe_insert(data_path='default_value',frame=frame)
    bump = node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .48
    bump.inputs['Distance'].default_value = .42
    wire(noise.outputs['Fac'],bump.inputs['Height'])
    wire(bump.outputs[0],refract.inputs['Normal'])
    wire(node('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
    wire(node('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    wire(refract.outputs[0],mix.inputs[2])
    wire(mix.outputs[0],node('ShaderNodeOutputMaterial').inputs[0])
    lathe('Thermal wake',[(.02,-20),(2.5,-15),(2.2,-7),(1.1,-.2)],mat,col,parent,32)
