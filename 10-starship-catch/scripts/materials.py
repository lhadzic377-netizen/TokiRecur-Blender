"""Physically based materials for the Starship catch scene."""
import bpy
from scene_utils import principled, add_noise_bump, add_color_noise, emission, volume


def flame_volume(name, color, density, emission_color, emission_strength):
    """Closed volume with soft radial edges and turbulent density, not a solid cone."""
    mat = volume(name, color, density, emission_color, emission_strength, 0.05)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    vol = next(n for n in nodes if n.type == 'PRINCIPLED_VOLUME')
    coord = nodes.new('ShaderNodeTexCoord')
    distance = nodes.new('ShaderNodeVectorMath')
    distance.operation = 'DISTANCE'
    distance.inputs[1].default_value = (0.5, 0.5, 0.5)
    falloff = nodes.new('ShaderNodeMapRange')
    falloff.inputs['From Min'].default_value = 0.08
    falloff.inputs['From Max'].default_value = 0.56
    falloff.inputs['To Min'].default_value = 1.0
    falloff.inputs['To Max'].default_value = 0.0
    falloff.clamp = True
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.5
    noise.inputs['Detail'].default_value = 3.0
    noise_range = nodes.new('ShaderNodeMapRange')
    noise_range.inputs['To Min'].default_value = density * 0.28
    noise_range.inputs['To Max'].default_value = density
    density_mult = nodes.new('ShaderNodeMath')
    density_mult.operation = 'MULTIPLY'
    emission_mult = nodes.new('ShaderNodeMath')
    emission_mult.operation = 'MULTIPLY'
    emission_mult.inputs[1].default_value = emission_strength
    links.new(coord.outputs['Generated'], distance.inputs[0])
    links.new(distance.outputs['Value'], falloff.inputs['Value'])
    links.new(coord.outputs['Generated'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], noise_range.inputs['Value'])
    links.new(falloff.outputs['Result'], density_mult.inputs[0])
    links.new(noise_range.outputs['Result'], density_mult.inputs[1])
    links.new(density_mult.outputs[0], vol.inputs['Density'])
    links.new(falloff.outputs['Result'], emission_mult.inputs[0])
    links.new(emission_mult.outputs[0], vol.inputs['Emission Strength'])
    vol.inputs['Density'].default_value = density
    turbulence = nodes.new('ShaderNodeMath')
    turbulence.operation = 'MULTIPLY'
    links.new(emission_mult.outputs[0],turbulence.inputs[0])
    links.new(noise.outputs['Fac'],turbulence.inputs[1])
    # Joined wake and core share a bounding box. Measure distance in local metres.
    def op(kind, a, b):
        n = nodes.new('ShaderNodeMath')
        n.operation = kind
        for i,v in enumerate((a,b)):
            if isinstance(v,(float,int)):
                n.inputs[i].default_value = v
            else:
                links.new(v,n.inputs[i])
        return n.outputs[0]
    local = coord.outputs['Object']
    parts = nodes.new('ShaderNodeSeparateXYZ')
    links.new(local,parts.inputs[0])
    x,y,z = parts.outputs
    radius = op('POWER',op('ADD',op('MULTIPLY',x,x),op('MULTIPLY',y,y)),.5)
    edge = op('MULTIPLY',op('SUBTRACT',noise.outputs['Fac'],.5),1.3)
    distance = op('ADD',radius,edge)
    soft = op('MAXIMUM',0,op('SUBTRACT',1,op('MULTIPLY',distance,1.65 if emission_strength>10 else .78)))
    axial = op('MAXIMUM',0,op('ADD',1,op('MULTIPLY',z,.073)))
    fade = op('MULTIPLY',soft,axial)
    links.new(op('MULTIPLY',fade,emission_strength*2),vol.inputs['Emission Strength'])
    links.new(op('MULTIPLY',fade,.12),vol.inputs['Density'])
    links.new(local,noise.inputs['Vector'])
    noise.inputs['Scale'].default_value = 1.5
    noise.noise_dimensions='4D'
    for frame in (1,313):
        noise.inputs['W'].default_value=frame*.18
        noise.inputs['W'].keyframe_insert(data_path='default_value',frame=frame)
    return mat


def make_materials():
    m = {}
    m['steel'] = principled('Ship | brushed stainless steel', (0.43, 0.48, 0.52), 0.92, 0.28)
    add_color_noise(m['steel'], [(0.18, (0.20, 0.24, 0.28)), (0.52, (0.46, 0.50, 0.54)), (0.82, (0.62, 0.64, 0.65))], 7.0, 2.0)
    add_noise_bump(m['steel'], 95.0, 0.16, 0.025, 2.0)
    m['steel_dark'] = principled('Ship | oxidised steel seams', (0.12, 0.15, 0.18), 0.85, 0.38)
    add_noise_bump(m['steel_dark'], 55.0, 0.22, 0.035)
    m['steel_light'] = principled('Ship | fresh weld highlights', (0.58, 0.61, 0.63), 0.9, 0.24)
    m['backing'] = principled('Heat shield | dark backing and gaps', (0.018, 0.022, 0.025), 0.15, 0.82)
    add_noise_bump(m['backing'], 42.0, 0.28, 0.06)
    tile_colors = [
        ('charcoal', (0.012, 0.016, 0.022)),
        ('basalt', (0.022, 0.025, 0.030)),
        ('scorched', (0.030, 0.022, 0.018)),
        ('ash', (0.055, 0.050, 0.045)),
        ('blue black', (0.010, 0.015, 0.025)),
        ('worn edge', (0.080, 0.075, 0.065)),
    ]
    m['tiles'] = []
    for label, color in tile_colors:
        mat = principled('Heat tile | ' + label, color, 0.0, 0.72)
        mat.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = 0.24
        add_color_noise(mat, [(0.2, tuple(v * 0.72 for v in color)), (0.8, tuple(min(1, v * 1.18 + 0.004) for v in color))], 18.0, 3.0)
        add_noise_bump(mat, 75.0, 0.16, 0.022, 2.0)
        m['tiles'].append(mat)
    m['tile_edge'] = principled('Heat tile | exposed edges', (0.11, 0.10, 0.09), 0.1, 0.68)
    m['black'] = principled('Markings | carbon black', (0.008, 0.012, 0.016), 0.25, 0.48)
    m['white'] = principled('Markings | warm white', (0.72, 0.75, 0.72), 0.15, 0.42)
    m['tower'] = principled('Tower | weathered galvanized steel', (0.08, 0.10, 0.12), 0.48, 0.56)
    add_color_noise(m['tower'], [(0.15, (0.030, 0.040, 0.050)), (0.52, (0.09, 0.11, 0.13)), (0.86, (0.16, 0.15, 0.13))], 4.0, 3.0)
    add_noise_bump(m['tower'], 32.0, 0.25, 0.08)
    m['tower_dark'] = principled('Tower | dark bracing', (0.075, 0.09, 0.10), 0.8, 0.48)
    add_noise_bump(m['tower_dark'], 28.0, 0.2, 0.06)
    m['rust'] = principled('Tower | oxide and wear', (0.20, 0.095, 0.045), 0.55, 0.65)
    m['yellow'] = principled('Safety | faded ochre', (0.65, 0.37, 0.08), 0.35, 0.5)
    m['rubber'] = principled('Catch rails | rubber bumpers', (0.025, 0.028, 0.027), 0.05, 0.88)
    m['concrete'] = principled('Pad | aged concrete', (0.25, 0.26, 0.24), 0.05, 0.88)
    add_color_noise(m['concrete'], [(0.2, (0.13, 0.14, 0.13)), (0.8, (0.34, 0.33, 0.29))], 3.5, 4.0)
    add_noise_bump(m['concrete'], 45.0, 0.35, 0.12)
    m['road'] = principled('Site | crushed dark aggregate', (0.075, 0.085, 0.075), 0.0, 0.94)
    add_noise_bump(m['road'], 60.0, 0.3, 0.08)
    m['mud'] = principled('Marsh | wet mud', (0.12, 0.13, 0.09), 0.0, 0.86)
    add_color_noise(m['mud'], [(0.2, (0.055, 0.065, 0.045)), (0.8, (0.19, 0.18, 0.11))], 5.0, 3.0)
    m['grass'] = principled('Marsh | dry coastal grass', (0.19, 0.20, 0.12), 0.0, 0.9)
    add_color_noise(m['grass'], [(0.15, (0.08, 0.10, 0.055)), (0.55, (0.20, 0.21, 0.12)), (0.9, (0.34, 0.30, 0.18))], 8.0, 2.0)
    m['grass_light'] = principled('Marsh | straw tips', (0.34, 0.31, 0.19), 0.0, 0.92)
    m['shrub'] = principled('Marsh | saltbush', (0.12, 0.16, 0.09), 0.0, 0.9)
    m['terrain'] = principled('Marsh | continuous mud and dry grass', (0.18, 0.19, 0.11), 0.0, 0.92)
    terrain_noise = add_color_noise(m['terrain'], [(0.18, (0.075, 0.085, 0.055)),
                                                    (0.48, (0.17, 0.18, 0.10)),
                                                    (0.72, (0.29, 0.27, 0.16)),
                                                    (0.90, (0.38, 0.34, 0.22))], 0.12, 4.0)
    terrain_coord = m['terrain'].node_tree.nodes.new('ShaderNodeTexCoord')
    m['terrain'].node_tree.links.new(terrain_coord.outputs['Object'], terrain_noise.inputs['Vector'])
    add_noise_bump(m['terrain'], 1.8, 0.22, 0.10, 3.0)
    m['water'] = principled('Gulf | tidal water', (.055, .092, .124), .39, .18)
    water_bsdf = m['water'].node_tree.nodes.get('Principled BSDF')
    water_bsdf.inputs['Transmission Weight'].default_value = 0
    water_bsdf.inputs['IOR'].default_value = 1.333
    add_noise_bump(m['water'], 2.5, 0.16, 0.10, 2.0)
    water_nodes = m['water'].node_tree.nodes
    water_links = m['water'].node_tree.links
    water_coord = water_nodes.new('ShaderNodeTexCoord')
    water_noise = next(n for n in water_nodes if n.type == 'TEX_NOISE')
    water_links.new(water_coord.outputs['Object'], water_noise.inputs['Vector'])
    m['engine'] = principled('Raptor | heat-treated alloy', (0.12, 0.13, 0.15), 0.88, 0.32)
    add_noise_bump(m['engine'], 38.0, 0.22, 0.04)
    m['engine_inner'] = principled('Raptor | copper throat', (0.38, 0.16, 0.065), 0.82, 0.28)
    m['pipe'] = principled('Raptor | insulated plumbing', (0.28, 0.30, 0.31), 0.72, 0.4)
    m['flame_outer'] = flame_volume('Exhaust | orange volumetric envelope', (1.0, 0.08, 0.006), 1.1, (1.0, .21, .018), 4)
    m['flame_inner'] = flame_volume('Exhaust | white-hot volumetric core', (1.0, 0.38, 0.055), 1.8, (1.0, .70, .32), 24)
    m['flame_core'] = emission('Exhaust | shock diamond cores', (1.0,.85,.61), 75)
    m['flame_blue'] = emission('Exhaust | methane blue root', (0.04, 0.12, 1.0), 1.0)
    m['smoke'] = volume('Pad | steam and dust volume', (0.42, 0.45, 0.43), 0.32, None, 0.0, 0.28)
    m['haze'] = volume('Atmosphere | coastal haze', (0.46, 0.55, 0.62), 0.00004, None, 0.0, 0.35)
    m['cloud'] = volume('Sky | thin cloud', (0.65, 0.67, 0.68), 0.008, None, 0.0, 0.1)
    cloud_nodes = m['cloud'].node_tree.nodes
    cloud_links = m['cloud'].node_tree.links
    cloud_vol = next(n for n in cloud_nodes if n.type == 'PRINCIPLED_VOLUME')
    cloud_coord = cloud_nodes.new('ShaderNodeTexCoord')
    cloud_noise = cloud_nodes.new('ShaderNodeTexNoise')
    cloud_noise.inputs['Scale'].default_value = 4.5
    cloud_noise.inputs['Detail'].default_value = 5.0
    cloud_ramp = cloud_nodes.new('ShaderNodeValToRGB')
    cloud_ramp.color_ramp.elements[0].position = 0.38
    cloud_ramp.color_ramp.elements[0].color = (0,0,0,1)
    cloud_ramp.color_ramp.elements[1].position = 0.72
    cloud_ramp.color_ramp.elements[1].color = (0.22,0.22,0.22,1)
    cloud_links.new(cloud_coord.outputs['Generated'], cloud_noise.inputs['Vector'])
    cloud_links.new(cloud_noise.outputs['Fac'], cloud_ramp.inputs['Fac'])
    cloud_links.new(cloud_ramp.outputs['Color'], cloud_vol.inputs['Density'])
    return m
