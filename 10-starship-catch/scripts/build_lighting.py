"""Golden-hour coastal lighting with a verified ray-direction sky shader."""
import math
from mathutils import Vector
import bpy
from scene_utils import collection, box, area_light


def build_lighting(m):
    col = collection('05 LIGHTING | golden hour and atmosphere')
    scene = bpy.context.scene
    world = bpy.data.worlds.new('Starbase | coastal gradient and procedural clouds')
    world.use_nodes = True
    scene.world = world
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputWorld')
    bg = nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 1.0
    coord = nodes.new('ShaderNodeTexCoord')
    separate = nodes.new('ShaderNodeSeparateXYZ')
    invert = nodes.new('ShaderNodeMath')
    invert.operation = 'MULTIPLY'
    invert.inputs[1].default_value = -1.0
    mapping = nodes.new('ShaderNodeMapRange')
    mapping.inputs['From Min'].default_value = -0.35
    mapping.inputs['From Max'].default_value = 0.65
    mapping.inputs['To Min'].default_value = 0.0
    mapping.inputs['To Max'].default_value = 1.0
    ramp = nodes.new('ShaderNodeValToRGB')
    colors = [(0.0, (0.20, 0.28, 0.34)),
              (0.35, (0.55, 0.38, 0.25)),
              (0.52, (0.20, 0.42, 0.70)),
              (1.0, (0.035, 0.12, 0.32))]
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    for i, (position, color) in enumerate(colors):
        element = ramp.color_ramp.elements[0] if i == 0 else ramp.color_ramp.elements.new(position)
        element.position = position
        element.color = (*color, 1)
    links.new(coord.outputs['Normal'], separate.inputs[0])
    links.new(separate.outputs['Z'], invert.inputs[0])
    links.new(invert.outputs[0], mapping.inputs['Value'])
    links.new(mapping.outputs['Result'], ramp.inputs['Fac'])

    # Soft procedural cloud cover, masked to the upper hemisphere and kept subtle.
    cloud_noise = nodes.new('ShaderNodeTexNoise')
    cloud_noise.inputs['Scale'].default_value = 5.0
    cloud_noise.inputs['Detail'].default_value = 4.0
    cloud_noise.inputs['Roughness'].default_value = 0.70
    cloud_ramp = nodes.new('ShaderNodeValToRGB')
    cloud_ramp.color_ramp.elements[0].position = 0.53
    cloud_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    cloud_ramp.color_ramp.elements[1].position = 0.72
    cloud_ramp.color_ramp.elements[1].color = (0.32, 0.32, 0.32, 1)
    sky_mask = nodes.new('ShaderNodeMapRange')
    sky_mask.inputs['From Min'].default_value = 0.02
    sky_mask.inputs['From Max'].default_value = 0.35
    sky_mask.inputs['To Min'].default_value = 0.0
    sky_mask.inputs['To Max'].default_value = 1.0
    sky_mask.clamp = True
    cloud_mask = nodes.new('ShaderNodeMath')
    cloud_mask.operation = 'MULTIPLY'
    cloud_mix = nodes.new('ShaderNodeMixRGB')
    cloud_mix.blend_type = 'MIX'
    cloud_mix.inputs['Color2'].default_value = (0.55, 0.62, 0.72, 1)
    links.new(coord.outputs['Normal'], cloud_noise.inputs['Vector'])
    links.new(cloud_noise.outputs['Fac'], cloud_ramp.inputs['Fac'])
    links.new(invert.outputs[0], sky_mask.inputs['Value'])
    links.new(cloud_ramp.outputs['Color'], cloud_mask.inputs[0])
    links.new(sky_mask.outputs['Result'], cloud_mask.inputs[1])
    links.new(cloud_mask.outputs[0], cloud_mix.inputs['Fac'])
    links.new(ramp.outputs['Color'], cloud_mix.inputs['Color1'])
    links.new(cloud_mix.outputs['Color'], bg.inputs['Color'])
    links.new(bg.outputs['Background'], out.inputs['Surface'])
    world.update_tag()

    sun_data = bpy.data.lights.new('Sun | low golden key', 'SUN')
    sun_data.energy = 3.0
    sun_data.color = (1.0, 0.73, 0.48)
    sun_data.angle = math.radians(7.0)
    sun = bpy.data.objects.new('Sun | low golden key', sun_data)
    col.objects.link(sun)
    sun.location = (-140, -170, 115)
    sun.rotation_euler = (Vector((0, 0, 65)) - sun.location).to_track_quat('-Z', 'Y').to_euler()
    area_light('Softbox | warm steel reflection', (-65, -85, 145), (0, 0, 82),
               (1.0, 0.72, 0.46), 100000, 65, col)
    area_light('Softbox | cool sky fill', (75, -35, 110), (0, 0, 80),
               (0.52, 0.67, 1.0), 50000, 55, col)
    area_light('Softbox | tower rim', (-35, 85, 150), (5, 0, 95),
               (1.0, 0.82, 0.60), 120000, 45, col)
    area_light('Softbox | broad frontal reflection', (0, -110, 105), (0, 0, 90),
               (0.72, 0.82, 1.0), 240000, 80, col)
    # Project rays onto a high cirrus layer. The low sun sits just right of the tower.
    direction = coord.outputs['Generated']
    def math_node(op, a, b):
        nd = nodes.new('ShaderNodeMath')
        nd.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(float,int)):
                nd.inputs[i].default_value = v
            else:
                links.new(v,nd.inputs[i])
        return nd.outputs[0]

    links.new(direction, separate.inputs[0])
    height = separate.outputs['Z']
    mapping.inputs['From Min'].default_value = -.25
    mapping.inputs['From Max'].default_value = .75
    links.new(height,mapping.inputs['Value'])
    for element,(pos,color) in zip(ramp.color_ramp.elements,[
            (.0,(.18,.22,.32)),(.25,(.99,.57,.31)),(.405,(.29,.41,.65)),(1,(.043,.11,.28))]):
        element.position = pos
        element.color = (*color,1)
    project = nodes.new('ShaderNodeVectorMath')
    project.operation = 'SCALE'
    links.new(direction,project.inputs[0])
    links.new(math_node('DIVIDE',1,math_node('MAXIMUM',.022,height)),project.inputs['Scale'])
    cloud_noise.inputs['Scale'].default_value = .44
    cloud_noise.inputs['Detail'].default_value = 8
    cloud_noise.inputs['Roughness'].default_value = .62
    cloud_ramp.color_ramp.elements[0].position = .465
    cloud_ramp.color_ramp.elements[1].position = .61
    cloud_ramp.color_ramp.elements[1].color = (.8,.8,.8,1)
    cloud_mix.inputs['Color2'].default_value = (.98,.73,.58,1)
    links.new(project.outputs[0],cloud_noise.inputs['Vector'])
    sky_mask.inputs['From Max'].default_value = .105
    links.new(height,sky_mask.inputs[0])
    glow = nodes.new('ShaderNodeVectorMath')
    glow.operation = 'DOT_PRODUCT'
    sun_dir = Vector((.735,.672,.114)).normalized()
    glow.inputs[1].default_value = sun_dir
    links.new(direction,glow.inputs[0])
    alignment = math_node('MAXIMUM',0,glow.outputs['Value'])
    color = cloud_mix.outputs[0]
    for exponent, energy, tint in ((9,1.2,(1,.47,.18)),(110,4,(1,.57,.26)),(1800,12,(1,.68,.3))):
        add = nodes.new('ShaderNodeMixRGB')
        add.blend_type = 'ADD'
        add.inputs[2].default_value = (*(x*energy for x in tint),1)
        links.new(math_node('POWER',alignment,exponent),add.inputs[0])
        links.new(color,add.inputs[1])
        color = add.outputs[0]
    links.new(color,bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .85
    sun.location = sun_dir * 500
    sun.rotation_euler = (-sun_dir).to_track_quat('-Z','Y').to_euler()
    sun.data.energy = 6
    sun.data.angle = math.radians(1.1)
    sun.data.color = (1,.61,.32)
    for lamp in col.objects:
        if lamp.type == 'LIGHT' and lamp.data.type == 'AREA':
            lamp.data.energy *= .23
    area_light('Coastal bounce',(-60,-39,134),(0,0,92),(.72,.81,1), 265000, 45, col)
    area_light('Warm arm reflector',(41,-26,118),(0,0,105),(1,.69,.46), 105000, 28, col)
    haze = None
    return {'collection': col, 'sun': sun, 'haze': haze}
