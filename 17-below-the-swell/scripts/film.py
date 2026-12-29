"""Builds the whole scene. Import and call build() from any Blender 5.2 session."""
import importlib
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import timeline as T
import shark
importlib.reload(T); importlib.reload(shark)
from shark import Nodes, mesh_object, attribute

CACHE = HERE.parent / 'cache'
TILE, RES, SEED = 150., 32, 11
OCEAN = dict(spectrum='PHILLIPS', wave_scale=5.6, wave_scale_min=.05, wind_velocity=14.5, choppiness=1.22, wave_alignment=.25, wave_direction=np.radians(262), damping=.45, foam_coverage=.03)
OFFSET, CLOCK = (0., 0.), 3.0              # which patch of sea, and when, the swimmer sits in
HAZE = .27                                 # per metre


# ---------------------------------------------------------------- shared shader pieces

def state_tree():
    """Values every material reads: under water or not, depth of the eye, lightning."""
    g = bpy.data.node_groups.new('Film State', 'ShaderNodeTree')
    n = Nodes(g)
    out = n.add('NodeGroupOutput')
    for name in ('Submerged', 'Depth', 'Flash', 'Flash Yaw', 'Clock', 'Shark Seen', 'Fish Seen'):
        g.interface.new_socket(name, in_out='OUTPUT', socket_type='NodeSocketFloat')
        v = n.add('ShaderNodeValue'); v.name = v.label = name
        g.links.new(v.outputs[0], out.inputs[name])
    return g


def state(n):
    k = n.add('ShaderNodeGroup'); k.node_tree = bpy.data.node_groups['Film State']
    return k.outputs


def fog_tree():
    """Colour of the water itself along a direction."""
    g = bpy.data.node_groups.new('Water Colour', 'ShaderNodeTree')
    g.interface.new_socket('Direction', in_out='INPUT', socket_type='NodeSocketVector')
    g.interface.new_socket('Colour', in_out='OUTPUT', socket_type='NodeSocketColor')
    n = Nodes(g)
    i, o = n.add('NodeGroupInput'), n.add('NodeGroupOutput')
    st = state(n)
    d = n.vmath('NORMALIZE', i.outputs[0])
    z = n.add('ShaderNodeSeparateXYZ', ins={0: d}).outputs[2]
    a = n.step(z, -.75, .30)
    b = n.math('POWER', n.step(z, -.05, 1.05), 1.5)
    col = n.mix(a, (.00010, .00026, .00040), (.0021, .0051, .0065))
    col = n.mix(b, col, (.0125, .0275, .0315))
    # Big slow unevenness, so the gloom isn't a flat gradient.
    cloud = n.add('ShaderNodeTexNoise', noise_dimensions='4D', ins={'Vector': d, 'W': n.math('MULTIPLY', st['Clock'], .05), 'Scale': 1.6, 'Detail': 3.}).outputs[0]
    dim = n.math('EXPONENT', n.math('MULTIPLY', st['Depth'], -.17))
    k = n.math('MULTIPLY', n.math('MULTIPLY', dim, n.step(cloud, .2, .8, .78, 1.22)), n.math('MULTIPLY_ADD', st['Flash'], .9, 1.))
    s = n.add('ShaderNodeVectorMath', operation='SCALE'); n.put(s.inputs[0], col); n.put(s.inputs['Scale'], k)
    g.links.new(s.outputs[0], o.inputs[0])
    return g


def fog(n, d):
    k = n.add('ShaderNodeGroup'); k.node_tree = bpy.data.node_groups['Water Colour']
    n.put(k.inputs[0], d)
    return k.outputs[0]


def caustic(n, st):
    """Moving net of light from the surface, matched to the fake sun direction."""
    p = n.add('ShaderNodeNewGeometry').outputs['Position']
    s = n.add('ShaderNodeSeparateXYZ', ins={0: p}).outputs
    q = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY_ADD', s[2], .22, s[0]), 1: n.math('MULTIPLY_ADD', s[2], -.30, s[1])}).outputs[0]
    warp = n.add('ShaderNodeTexNoise', noise_dimensions='4D', ins={'Vector': q, 'W': n.math('MULTIPLY', st['Clock'], .55), 'Scale': 1.3, 'Detail': 2.}).outputs[1]
    q = n.vmath('ADD', q, n.vmath('SCALE', warp, scale=.55))
    out = None
    for scale, w in ((2.3, .9), (3.6, 1.25)):
        v = n.add('ShaderNodeTexVoronoi', voronoi_dimensions='4D', feature='SMOOTH_F1', ins={'Vector': q, 'W': n.math('MULTIPLY', st['Clock'], w), 'Scale': scale, 'Smoothness': .35}).outputs[0]
        v = n.math('POWER', n.math('MULTIPLY', v, 1.25), 3.2)
        out = v if out is None else n.math('ADD', out, v)
    return out


def veil(n, shader, albedo=None, seen_by=None):
    """Sinks a surface into the water with distance, and dapples it with light from above."""
    st = state(n)
    lp = n.add('ShaderNodeLightPath').outputs
    geo = n.add('ShaderNodeNewGeometry').outputs
    if albedo is not None:
        nz = n.add('ShaderNodeSeparateXYZ', ins={0: geo['Normal']}).outputs[2]
        lit = n.math('MULTIPLY', n.math('POWER', n.step(nz, -.15, 1.), 1.6), n.math('MULTIPLY_ADD', caustic(n, st), .19, .012))
        z = n.add('ShaderNodeSeparateXYZ', ins={0: geo['Position']}).outputs[2]
        lit = n.math('MULTIPLY', lit, n.math('EXPONENT', n.math('MULTIPLY', z, .10)))
        lit = n.math('MULTIPLY', lit, n.math('MULTIPLY', st['Submerged'], n.math('MULTIPLY_ADD', st['Flash'], 2., 1.)))
        c = n.mix(1., albedo, (.50, .92, 1.), 'MULTIPLY')
        shader = n.add('ShaderNodeAddShader', ins={0: shader, 1: n.add('ShaderNodeEmission', ins={0: c, 1: lit}).outputs[0]}).outputs[0]
    d = n.math('ADD', n.math('MULTIPLY', n.add('ShaderNodeCameraData').outputs[2], lp['Is Camera Ray']),
               n.math('MULTIPLY', lp['Ray Length'], n.math('SUBTRACT', 1., lp['Is Camera Ray'])))
    seen = n.math('SUBTRACT', 1., n.math('MAXIMUM', lp['Is Diffuse Ray'], lp['Is Shadow Ray']))
    clear = n.math('EXPONENT', n.math('MULTIPLY', d, -HAZE))
    if seen_by:
        clear = n.math('MULTIPLY', clear, st[seen_by])
    f = n.math('SUBTRACT', 1., clear)
    f = n.math('MULTIPLY', n.math('MULTIPLY', f, seen), st['Submerged'])
    em = n.add('ShaderNodeEmission', ins={0: fog(n, n.vmath('SCALE', geo['Incoming'], scale=-1.))}).outputs[0]
    return n.add('ShaderNodeMixShader', ins={0: f, 1: shader, 2: em}).outputs[0]


# ---------------------------------------------------------------- sky

def sky_tree():
    g = bpy.data.node_groups.new('Storm Sky', 'ShaderNodeTree')
    g.interface.new_socket('Direction', in_out='INPUT', socket_type='NodeSocketVector')
    g.interface.new_socket('Colour', in_out='OUTPUT', socket_type='NodeSocketColor')
    n = Nodes(g)
    i, o = n.add('NodeGroupInput'), n.add('NodeGroupOutput')
    st = state(n)
    d = n.vmath('NORMALIZE', i.outputs[0])
    x, y, z = n.add('ShaderNodeSeparateXYZ', ins={0: d}).outputs
    zz = n.math('ABSOLUTE', z)
    inv = n.math('DIVIDE', 1., n.math('ADD', zz, .11))
    drift = n.math('MULTIPLY', st['Clock'], .035)
    p = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', x, inv), 1: n.math('ADD', n.math('MULTIPLY', y, inv), drift), 2: n.math('MULTIPLY', st['Clock'], .012)}).outputs[0]
    big = n.noise(p, .34, 10, .60, .9)
    low = n.noise(n.vmath('ADD', p, (7.3, 2.1, 0)), .95, 10, .64, 1.1)
    mass = n.step(n.math('ADD', n.math('MULTIPLY', big, .68), n.math('MULTIPLY', low, .32)), .36, .66)
    lum = n.mix(mass, (.100, .120, .138), (.011, .015, .019))
    shade = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: lum}); n.put(shade.inputs['Scale'], n.step(zz, .02, .85, 1., .30)); lum = shade.outputs[0]
    # A tired strip of last light under the cloud deck, brightest off to one side.
    side = n.vmath('DOT_PRODUCT', d, (.42, .90, 0), 1)
    band = n.math('MULTIPLY', n.step(zz, .20, .015), n.step(side, -.3, 1., .35, 1.))
    band = n.math('MULTIPLY', band, n.step(low, .30, .75, 1., .35))
    lum = n.mix(n.math('MULTIPLY', band, .85), lum, (.215, .238, .245))
    # Rain hanging over the horizon.
    rain = n.noise(n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', n.math('ARCTAN2', x, y), 2.1), 1: n.math('MULTIPLY', zz, .9)}).outputs[0], 1.6, 5, .55)
    lum = n.mix(n.math('MULTIPLY', n.step(zz, .24, .0), n.step(rain, .40, .72, 0., .55)), lum, (.060, .072, .082))
    # Sheet lightning glows from inside the clouds.
    yaw = n.math('RADIANS', st['Flash Yaw'])
    strike = n.add('ShaderNodeCombineXYZ', ins={0: n.math('SINE', yaw), 1: n.math('COSINE', yaw), 2: .22}).outputs[0]
    near = n.math('POWER', n.math('MAXIMUM', n.vmath('DOT_PRODUCT', d, n.vmath('NORMALIZE', strike), 1), 0.), 9.)
    glow = n.math('MULTIPLY_ADD', near, n.step(mass, 1., .1, .35, 2.4), .10)
    glow = n.math('MULTIPLY', glow, n.math('MULTIPLY', st['Flash'], .42))
    fl = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: (.62, .74, 1.)}); n.put(fl.inputs['Scale'], glow)
    g.links.new(n.vmath('ADD', lum, fl.outputs[0]), o.inputs[0])
    return g


def sky(n, d):
    k = n.add('ShaderNodeGroup'); k.node_tree = bpy.data.node_groups['Storm Sky']
    n.put(k.inputs[0], d)
    return k.outputs[0]


def world(sc):
    w = bpy.data.worlds.new('Storm'); sc.world = w
    w.use_nodes = True; w.node_tree.nodes.clear()
    n = Nodes(w.node_tree)
    out = n.add('ShaderNodeOutputWorld')
    st, lp = state(n), n.add('ShaderNodeLightPath').outputs
    d = n.add('ShaderNodeTexCoord').outputs['Generated']
    z = n.add('ShaderNodeSeparateXYZ', ins={0: d}).outputs[2]
    air = n.mix(n.step(z, .0, -.03), sky(n, d), (.004, .008, .010))
    # Under water: straight looks see the haze, light on objects falls from above.
    down = n.math('MULTIPLY', n.math('MULTIPLY_ADD', n.math('POWER', n.step(z, -.15, 1.), 1.7), .92, .08), n.math('EXPONENT', n.math('MULTIPLY', st['Depth'], -.13)))
    down = n.math('MULTIPLY', down, n.math('MULTIPLY_ADD', st['Flash'], 1.6, 1.))
    s = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: (.085, .155, .170)}); n.put(s.inputs['Scale'], down)
    soft = n.vmath('ADD', s.outputs[0], fog(n, d))
    through = n.math('MULTIPLY', lp['Is Transmission Ray'], n.step(z, .0, .02))
    up = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: sky(n, d)}); up.inputs['Scale'].default_value = 1.9
    wet = n.mix(lp['Is Diffuse Ray'], n.mix(through, fog(n, d), up.outputs[0]), soft)
    n.put(out.inputs[0], n.add('ShaderNodeBackground', ins={0: n.mix(st['Submerged'], air, wet)}).outputs[0])
    w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 512


# ---------------------------------------------------------------- sea

def sea_material():
    m, n, out = shark.material('Black Water')
    st = state(n)
    geo = n.add('ShaderNodeNewGeometry').outputs
    lp = n.add('ShaderNodeLightPath').outputs
    p, t = geo['Position'], st['Clock']
    dist = n.add('ShaderNodeCameraData').outputs[2]
    far = n.step(dist, 6., 55.)

    def waves(scale, speed, detail, stretch=(1, 1, 1)):
        return n.add('ShaderNodeTexNoise', noise_dimensions='4D', ins={'Vector': n.vmath('MULTIPLY', p, stretch), 'W': n.math('MULTIPLY', t, speed), 'Scale': scale, 'Detail': detail, 'Roughness': .55, 'Distortion': .35}).outputs[0]
    h = n.math('ADD', n.math('MULTIPLY', waves(1.15, .75, 3, (1, 1.7, 1)), .120), n.math('MULTIPLY', waves(4.6, 1.3, 3, (1, 1.5, 1)), .030))
    fine = n.math('MULTIPLY', waves(17., 2.4, 2), n.math('MULTIPLY', n.math('SUBTRACT', 1., far), .0065))
    # Rain pocks: rings that open and die in every little cell.
    vor = n.add('ShaderNodeTexVoronoi', ins={'Vector': n.vmath('ADD', p, n.vmath('MULTIPLY', n.vmath('FLOOR', n.vmath('SCALE', p, scale=0.)), (0, 0, 0))), 'Scale': 10.})
    rnd = n.add('ShaderNodeSeparateColor', ins={0: vor.outputs[1]}).outputs
    ph = n.math('FRACT', n.math('MULTIPLY_ADD', t, n.math('MULTIPLY_ADD', rnd[1], 1.1, 1.3), rnd[0]))
    ring = n.math('SUBTRACT', vor.outputs[0], n.math('MULTIPLY', ph, .52))
    ring = n.math('MULTIPLY', n.math('COSINE', n.math('MULTIPLY', ring, 60.)), n.math('EXPONENT', n.math('MULTIPLY', n.math('MULTIPLY', ring, ring), -160.)))
    ring = n.math('MULTIPLY', n.math('MULTIPLY', ring, n.math('SUBTRACT', 1., ph)), n.math('MULTIPLY', n.step(dist, 16., 3.), .0038))
    h = n.math('ADD', h, n.math('ADD', fine, ring))
    bump = n.add('ShaderNodeBump', ins={'Height': h, 'Distance': 1., 'Strength': .72}).outputs[0]
    # Above: near-black water that mirrors the sky, a little green where crests are thin.
    z = n.add('ShaderNodeSeparateXYZ', ins={0: p}).outputs[2]
    thin = n.math('MULTIPLY', n.step(z, .3, 2.6), n.step(n.add('ShaderNodeLayerWeight', ins={0: .5, 1: bump}).outputs[1], .35, .95))
    body = n.mix(thin, (.0022, .0052, .0062), (.0060, .0140, .0145))
    s = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: body}); n.put(s.inputs['Scale'], n.math('MULTIPLY_ADD', st['Flash'], .9, 1.))
    rough = n.math('MULTIPLY_ADD', far, .17, .035)
    top = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': (.0015, .003, .0035, 1), 'Roughness': rough, 'IOR': 1.333, 'Normal': bump, 'Emission Color': s.outputs[0], 'Emission Strength': 1.}).outputs[0]
    # Foam: torn lace on the crests and long wind streaks.
    foam = n.math('ADD', n.attr('foam'), n.math('MULTIPLY', n.attr('crest'), .85))
    warp = n.vmath('SCALE', n.add('ShaderNodeTexNoise', noise_dimensions='4D', ins={'Vector': p, 'W': n.math('MULTIPLY', t, .22), 'Scale': 1.7, 'Detail': 5.}).outputs[1], scale=.62)
    q = n.vmath('ADD', p, warp)
    holes = None
    for sc_, w_ in ((3.1, .62), (8.5, .38)):
        v_ = n.add('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE', ins={'Vector': q, 'Scale': sc_}).outputs[0]
        v_ = n.math('MULTIPLY', n.step(v_, .30, .0), w_)
        holes = v_ if holes is None else n.math('ADD', holes, v_)
    lace = n.math('ADD', n.math('MULTIPLY', holes, .62), n.math('MULTIPLY', waves(5.5, .4, 9), .55))
    crest = n.step(foam, .18, .85)
    cap = n.math('MULTIPLY', n.step(n.math('ADD', n.math('MULTIPLY', crest, .55), lace), .60, .98), n.step(crest, .02, .30))
    streak = n.math('MULTIPLY', n.step(waves(.42, .08, 8, (3.0, .28, 1)), .50, .70), n.step(lace, .52, .86, 0., .42))
    fcol = n.math('MAXIMUM', cap, streak)
    fb = n.add('ShaderNodeBump', ins={'Height': n.math('MULTIPLY', n.math('ADD', lace, waves(60., 1., 4)), .05), 'Distance': 1., 'Strength': .9, 'Normal': bump}).outputs[0]
    fc = n.mix(n.step(lace, .55, 1.05), (.16, .20, .21), (.66, .69, .70))
    # Foam scatters light from every side; the painted sky alone underlights it.
    lift = n.math('MULTIPLY_ADD', st['Flash'], .10, .075)
    lift = n.math('MULTIPLY', lift, n.step(n.add('ShaderNodeSeparateXYZ', ins={0: fb}).outputs[2], .1, 1., .45, 1.1))
    white = n.add('ShaderNodeAddShader', ins={0: n.add('ShaderNodeBsdfDiffuse', ins={0: fc, 'Normal': fb}).outputs[0], 1: n.add('ShaderNodeEmission', ins={0: n.mix(1., fc, (.78, .96, 1.), 'MULTIPLY'), 1: lift}).outputs[0]}).outputs[0]
    top = n.add('ShaderNodeMixShader', ins={0: n.math('MULTIPLY', fcol, .92), 1: top, 2: white}).outputs[0]
    # Distance: rain haze eats the far swells.
    yaw = n.math('RADIANS', st['Flash Yaw'])
    toward = n.vmath('DOT_PRODUCT', n.vmath('SCALE', geo['Incoming'], scale=-1.), n.add('ShaderNodeCombineXYZ', ins={0: n.math('SINE', yaw), 1: n.math('COSINE', yaw)}).outputs[0], 1)
    mc = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: (.080, .096, .106)})
    n.put(mc.inputs['Scale'], n.math('MULTIPLY_ADD', st['Flash'], n.math('MULTIPLY', n.math('POWER', n.math('MAXIMUM', toward, 0.), 5.), 1.5), 1.))
    mist = n.add('ShaderNodeEmission', ins={0: mc.outputs[0]}).outputs[0]
    top = n.add('ShaderNodeMixShader', ins={0: n.math('MULTIPLY', n.math('SUBTRACT', 1., n.math('EXPONENT', n.math('MULTIPLY', dist, -.0062))), lp['Is Camera Ray']), 1: top, 2: mist}).outputs[0]
    # Below: clear water-to-air glass, so sky shows only through the bright window overhead.
    chop = n.math('ADD', n.math('MULTIPLY', h, 1.5), n.math('MULTIPLY', waves(2.3, .9, 3, (1, 1.8, 1)), .095))
    ub = n.add('ShaderNodeBump', ins={'Height': chop, 'Distance': 1., 'Strength': .95}).outputs[0]
    focus = n.math('MULTIPLY_ADD', n.math('POWER', n.step(n.math('ADD', n.math('MULTIPLY', waves(1.9, .9, 4, (1, 2.0, 1)), .6), n.math('MULTIPLY', waves(6.5, 1.5, 3, (1, 1.7, 1)), .4)), .36, .66), 1.6), 1.75, .16)
    tint = n.add('ShaderNodeVectorMath', operation='SCALE', ins={0: (.78, .94, .97)}); n.put(tint.inputs['Scale'], focus)
    under = n.add('ShaderNodeBsdfGlass', ins={0: tint.outputs[0], 'Roughness': 0., 'IOR': 1.333, 'Normal': ub}).outputs[0]
    dark = n.add('ShaderNodeEmission', ins={0: (.012, .024, .027, 1)}).outputs[0]
    under = n.add('ShaderNodeMixShader', ins={0: n.math('MULTIPLY', cap, .6), 1: under, 2: dark}).outputs[0]
    under = veil(n, under)
    both = n.add('ShaderNodeMixShader', ins={0: st['Submerged'], 1: top, 2: under}).outputs[0]
    ghost = n.math('MULTIPLY', n.math('MAXIMUM', lp['Is Diffuse Ray'], lp['Is Shadow Ray']), st['Submerged'])
    n.put(out.inputs[0], n.add('ShaderNodeMixShader', ins={0: ghost, 1: both, 2: n.add('ShaderNodeBsdfTransparent').outputs[0]}).outputs[0])
    return m


def sea(coll):
    me = bpy.data.meshes.new('Sea'); ob = bpy.data.objects.new('Sea', me); coll.objects.link(ob)
    me.materials.append(sea_material())
    m = ob.modifiers.new('Ocean', 'OCEAN')
    m.geometry_mode = 'GENERATE'; m.spatial_size = int(TILE); m.repeat_x = m.repeat_y = 1
    m.resolution = m.viewport_resolution = RES; m.random_seed = SEED
    for k, v in OCEAN.items():
        setattr(m, k, v)
    m.use_foam = True; m.foam_layer_name = 'foam'
    m.time = CLOCK; m.keyframe_insert('time', frame=1)
    m.time = CLOCK + (T.FRAMES - 1) / T.FPS; m.keyframe_insert('time', frame=T.FRAMES)
    linear(ob)
    ob.location = (*OFFSET, 0)
    ob.cycles.use_motion_blur = False
    smooth = ob.modifiers.new('Smooth', 'NODES')
    g = bpy.data.node_groups.new('Smooth Sea', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = Nodes(g)
    # One big swell rides in on top of the ordinary sea and leans as it comes.
    ahead, grown = n.add('ShaderNodeValue'), n.add('ShaderNodeValue')
    for i in range(T.FRAMES):
        a, b = T.rogue(i / T.FPS)
        for v, x in ((ahead, a), (grown, b)):
            v.outputs[0].default_value = float(x); v.outputs[0].keyframe_insert('default_value', frame=i + 1)
    R = T.ROGUE; th = np.radians(R['yaw'])
    p = n.add('GeometryNodeInputPosition').outputs[0]
    along = n.vmath('DOT_PRODUCT', p, (np.sin(th), np.cos(th), 0), 1)
    across = n.vmath('DOT_PRODUCT', p, (np.cos(th), -np.sin(th), 0), 1)
    rag = n.math('MULTIPLY_ADD', n.noise(n.vmath('MULTIPLY', p, (1, .15, 0)), .085, 3), 7., -3.5)
    q = n.math('DIVIDE', n.math('ADD', n.math('SUBTRACT', along, ahead.outputs[0]), rag), R['long'])
    lobe = n.math('EXPONENT', n.math('MULTIPLY', n.math('POWER', n.math('ABSOLUTE', q), 1.7), -1.))
    side = n.math('EXPONENT', n.math('MULTIPLY', n.math('POWER', n.math('ABSOLUTE', n.math('DIVIDE', across, R['wide'])), 2.), -1.))
    a = n.math('MULTIPLY', n.math('MULTIPLY', n.math('MULTIPLY', lobe, side), grown.outputs[0]), n.math('MULTIPLY_ADD', n.noise(p, .11, 3), .7, .65))
    peak = n.math('POWER', a, 1.8)
    push = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', peak, -np.sin(th) * R['lean']), 1: n.math('MULTIPLY', peak, -np.cos(th) * R['lean']), 2: n.math('MULTIPLY', a, R['high'])}).outputs[0]
    s = n.add('GeometryNodeSetPosition', ins={0: n.add('NodeGroupInput').outputs[0], 'Offset': push})
    s = n.add('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT', ins={0: s.outputs[0], 'Name': 'crest', 'Value': n.step(a, .55, 1.0)})
    s = n.add('GeometryNodeSetShadeSmooth', ins={0: s.outputs[0]})
    s = n.add('GeometryNodeSetMaterial', ins={0: s.outputs[0]}); s.inputs[2].default_value = me.materials[0]
    g.links.new(s.outputs[0], n.add('NodeGroupOutput').inputs[0])
    smooth.node_group = g
    # The patch tiles, so eight cheap copies carry it to the horizon.
    src = bpy.data.collections.new('Sea Tile'); coll.objects.unlink(ob); src.objects.link(ob); coll.children.link(src)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if i or j:
                e = bpy.data.objects.new('Sea Copy', None); e.instance_type = 'COLLECTION'; e.instance_collection = src
                e.location = (i * TILE, j * TILE, 0); e.empty_display_size = .1; e.hide_select = True
                coll.objects.link(e)
    return ob


def linear(ob):
    act = ob.animation_data.action if ob.animation_data else None
    for c in curves(act):
        for k in c.keyframe_points:
            k.interpolation = 'LINEAR'


def curves(act):
    if act is None:
        return
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def surface(ob, xy, frames):
    """Height and slope of the moving sea under a point, read from the real mesh."""
    out, spray = [], []
    rng = np.random.default_rng(3)
    for f, (x, y) in zip(frames, xy):
        bpy.context.scene.frame_set(int(f))
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.data
        v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
        d = (v[:, 0] + OFFSET[0] - x) ** 2 + (v[:, 1] + OFFSET[1] - y) ** 2
        k = np.flatnonzero(d < .7 ** 2)
        w = np.exp(-d[k] / .20 ** 2)
        A = np.c_[np.ones(len(k)), v[k, 0] + OFFSET[0] - x, v[k, 1] + OFFSET[1] - y] * w[:, None] ** .5
        if 60 <= f <= 190 and 'crest' in me.attributes:
            cr = np.empty(len(v), np.float32); me.attributes['crest'].data.foreach_get('value', cr)
            k_ = np.flatnonzero((cr > .72) & (d < 45 ** 2))
            if len(k_):
                k_ = rng.choice(k_, min(len(k_), 260), replace=False)
                spray.append(np.c_[np.full(len(k_), f), v[k_] + [OFFSET[0], OFFSET[1], 0]])
        out.append(np.linalg.lstsq(A, v[k, 2] * w ** .5, rcond=None)[0])
    np.save(CACHE / 'spray.npy', np.concatenate(spray) if spray else np.zeros((0, 4)))
    return np.array(out)


# ---------------------------------------------------------------- camera

def camera(sc, coll, sea_ob, rebuild=False):
    path = CACHE / 'camera.npz'
    f = np.arange(1, T.FRAMES + 1); t = T.time(f)
    yaw, pitch, roll = T.look(t)
    sx, sy = T.sway(t)
    if rebuild or not path.exists():
        s = surface(sea_ob, np.stack([sx, sy], 1), f)
        h = T.above(t)
        level = np.convolve(np.pad(s[:, 0], 12, 'edge'), np.hanning(27)[1:-1] / np.hanning(27)[1:-1].sum(), 'valid')
        ride = np.clip((t - 5.0) / .7, 0, 1)                    # floats on the swell, then the water takes over
        fade = np.exp(-np.clip(-h, 0, 9) * .55)
        base = level * (1 - ride) + s[:, 0] * ride
        base = np.maximum(base, s[:, 0] - .10 * (1 - ride))
        z = base * np.where(h < 0, fade, 1) + h
        np.savez(path, z=z, surf=s, h=z - s[:, 0], xy=np.stack([sx, sy], 1), ypr=np.stack([yaw, pitch, roll], 1), t=t)
    c = np.load(path)
    cam = bpy.data.cameras.new('Swimmer'); ob = bpy.data.objects.new('Swimmer', cam); coll.objects.link(ob); sc.camera = ob
    cam.lens, cam.sensor_width = T.LENS, T.SENSOR
    cam.clip_start, cam.clip_end = .004, 900
    cam.dof.use_dof = True; cam.dof.aperture_fstop = 5.6
    ob.rotation_mode = 'QUATERNION'
    prev = None
    for i, fr in enumerate(f):
        ob.location = (sx[i], sy[i], c['z'][i])
        q = Matrix(T.basis(yaw[i], pitch[i], roll[i])).to_quaternion()
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        ob.rotation_quaternion = prev = q
        ob.keyframe_insert('location', frame=fr); ob.keyframe_insert('rotation_quaternion', frame=fr)
    for tt, d in ((0, 9), (5.6, 5), (6.6, .8), (8.2, 1.5), (9.8, 3), (13, 3), (21.5, 5), (22.4, 4.5), (22.9, 1.6), (23.05, .7), (23.2, .35)):
        cam.dof.focus_distance = d; cam.dof.keyframe_insert('focus_distance', frame=tt * T.FPS + 1)
    return ob, c


def key_state(c):
    g = bpy.data.node_groups['Film State']
    t = T.time(np.arange(1, T.FRAMES + 1))
    for i, tt in enumerate(t):
        fl, yaw = T.flash(tt)
        vals = {'Submerged': float(c['h'][i] < 0), 'Depth': float(max(-c['h'][i], 0)), 'Flash': float(fl), 'Flash Yaw': yaw, 'Clock': float(tt),
                'Shark Seen': T.SHARK_SEEN(tt), 'Fish Seen': T.FISH_SEEN(tt)}
        for k, v in vals.items():
            s = g.nodes[k].outputs[0]; s.default_value = v; s.keyframe_insert('default_value', frame=i + 1)
    for cu in curves(g.animation_data.action):
        flat = 'CONSTANT' if ('Submerged' in cu.data_path or 'Flash' in cu.data_path) else 'LINEAR'
        for k in cu.keyframe_points:
            k.interpolation = flat


# ---------------------------------------------------------------- bubbles

def bubble_field(c):
    """Every bubble's birthplace, birth time, size and kick, in world space."""
    rng = np.random.default_rng(5)
    t, R = c['t'], [T.basis(*a) for a in c['ypr']]
    pos = np.c_[c['xy'], c['z']]
    rows = []

    def at(tt):
        i = int(np.clip(round(tt * T.FPS), 0, T.FRAMES - 1))
        return pos[i], R[i]
    # Going under: a white burst of tiny bubbles all around the mask.
    for _ in range(15000):
        b = 6.62 + rng.gamma(2.2, .20)
        p, r = at(b)
        d = rng.gamma(2.0, .19) + .09
        dirn = r @ np.array([rng.normal(0, .55), rng.normal(.15, .50), -1.])
        o = p + dirn / np.linalg.norm(dirn) * d
        rows.append([*o, b, min(.0003 + rng.gamma(1.05, .00085), .009), *(rng.normal(0, .35, 3) + [0, 0, -.55 * rng.random()]), rng.gamma(2.0, .75) + .5])
    # Breaths, let out below the mask and rolling up past it.
    for b0, count in [(b, 95) for b in T.BREATHS] + [(T.STARTLE, 42)]:
        for _ in range(count):
            b = b0 + rng.uniform(0, 1.05) ** 1.2
            p, r = at(b)
            o = p + r @ np.array([rng.normal(0, .045), -.17 + rng.normal(0, .02), -.13 + rng.normal(0, .03)])
            kick = r @ np.array([rng.normal(0, .55), rng.normal(-.05, .15), -.75 * rng.random()])
            rows.append([*o, b, min(.0010 + rng.gamma(1.5, .0021), .012), *kick, 9])
    # Thin strings rising out of the dark.
    for k, (yaw, dist) in enumerate([(-30, 2.6), (-13, 1.9), (-6, 3.6), (4, 2.7), (13, 2.1), (21, 3.4), (34, 2.4), (-22, 4.0), (28, 4.4), (52, 3.0), (-48, 3.2)]):
        bx, by = np.array([.0, .4]) + dist * np.array([np.sin(np.radians(yaw)), np.cos(np.radians(yaw))])
        b, big = -25. + rng.uniform(0, 2), rng.uniform(.75, 1.2)
        while b < 1.:
            rows.append([bx + rng.normal(0, .012), by + rng.normal(0, .012), -7.5, b, min(big * (.0030 + rng.gamma(2, .0017)), .0115), 0, 0, 0, 60])
            b += rng.exponential(.42) + .07
            if rng.random() < .05:
                b += rng.uniform(.8, 2.0)
    return np.array(rows, np.float32)


def bubbles(coll, c):
    a = bubble_field(c)
    swell = c['z'] - T.above(c['t'])
    still = np.where(a[:, 3] < 0, 0, np.interp(a[:, 3], c['t'], swell))
    m, n, out = shark.material('Bubble')
    # Past the critical angle a bubble is a mirror: a silver ring that shows the bright surface, clear in the middle.
    st = state(n)
    geo = n.add('ShaderNodeNewGeometry').outputs
    edge = n.math('SUBTRACT', 1., n.math('ABSOLUTE', n.vmath('DOT_PRODUCT', geo['Normal'], geo['Incoming'], 1)))
    ring = n.step(edge, .12, .46)
    up = n.add('ShaderNodeSeparateXYZ', ins={0: n.vmath('REFLECT', n.vmath('SCALE', geo['Incoming'], scale=-1.), geo['Normal'])}).outputs[2]
    nz = n.add('ShaderNodeSeparateXYZ', ins={0: geo['Normal']}).outputs[2]
    glow = n.math('ADD', n.math('MULTIPLY_ADD', n.math('POWER', n.step(up, -.5, .95), 2.), .62, .035), n.math('MULTIPLY', n.math('POWER', n.step(nz, .55, 1.), 3.), .9))
    glow = n.math('MULTIPLY', glow, n.math('EXPONENT', n.math('MULTIPLY', st['Depth'], -.60)))
    glow = n.math('MULTIPLY', glow, n.math('MULTIPLY_ADD', st['Flash'], 1.6, 1.75))
    ball = n.add('ShaderNodeMixShader', ins={0: n.math('MAXIMUM', n.math('MULTIPLY', ring, .92), n.math('MULTIPLY', n.step(nz, .80, .97), .7)),
                 1: n.add('ShaderNodeBsdfTransparent').outputs[0], 2: n.add('ShaderNodeEmission', ins={0: (.092, .150, .162, 1), 1: glow}).outputs[0]}).outputs[0]
    n.put(out.inputs[0], veil(n, ball))
    m.use_transparent_shadow = True
    me = bpy.data.meshes.new('Bubbles'); me.vertices.add(len(a)); me.vertices.foreach_set('co', a[:, :3].ravel()); me.update()
    me.materials.append(m)
    ob = bpy.data.objects.new('Bubbles', me); coll.objects.link(ob)
    attribute(ob, 'born', a[:, 3]); attribute(ob, 'rad', a[:, 4]); attribute(ob, 'kick', a[:, 5:8]); attribute(ob, 'life', a[:, 8]); attribute(ob, 'still', still)
    g = bpy.data.node_groups.new('Rising Bubbles', 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = Nodes(g)

    def attr(name, kind='FLOAT'):
        k = n.add('GeometryNodeInputNamedAttribute', data_type=kind); k.inputs[0].default_value = name
        return k.outputs[0]
    age = n.math('SUBTRACT', n.math('SUBTRACT', n.add('GeometryNodeInputSceneTime').outputs['Seconds'], 1 / T.FPS), attr('born'))
    r = attr('rad')
    # Small ones hang, big ones climb.
    speed = n.math('MINIMUM', n.math('MULTIPLY_ADD', r, 62., .05), .34)
    # The whole body of water rides the swell, bubbles and swimmer together.
    ride = n.add('ShaderNodeValue'); ride.name = 'Swell'
    roof = n.add('ShaderNodeValue'); roof.name = 'Surface'
    slow = n.math('SUBTRACT', 1., n.math('EXPONENT', n.math('MULTIPLY', age, -4.5)))
    kick = n.vmath('SCALE', attr('kick', 'FLOAT_VECTOR'), scale=n.math('MULTIPLY', slow, .222))
    idx = n.add('GeometryNodeInputIndex').outputs[0]
    ph = n.math('MULTIPLY_ADD', age, n.math('MULTIPLY_ADD', n.math('FRACT', n.math('MULTIPLY', idx, .618)), 5., 7.), n.math('MULTIPLY', idx, 2.4))
    amp = n.math('MINIMUM', n.math('MULTIPLY', r, 1.8), .012)
    off = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', n.math('SINE', ph), amp), 1: n.math('MULTIPLY', n.math('COSINE', ph), amp), 2: n.math('ADD', n.math('MULTIPLY', speed, age), n.math('SUBTRACT', ride.outputs[0], attr('still')))}).outputs[0]
    setp = n.add('GeometryNodeSetPosition', ins={0: n.add('NodeGroupInput').outputs[0], 'Offset': n.vmath('ADD', kick, off)})
    z = n.add('ShaderNodeSeparateXYZ', ins={0: n.add('GeometryNodeInputPosition').outputs[0]}).outputs[2]
    alive = n.math('MULTIPLY', n.math('GREATER_THAN', age, 0.), n.math('MULTIPLY', n.math('LESS_THAN', age, attr('life')), n.math('LESS_THAN', z, n.math('SUBTRACT', roof.outputs[0], .12))))
    # Every bubble always exists, at zero size when unborn: motion blur pairs instances by number.
    pts = n.add('GeometryNodeMeshToPoints', ins={0: setp.outputs[0]})
    ico = n.add('GeometryNodeMeshIcoSphere', ins={'Radius': 1., 'Subdivisions': 4})
    sm = n.add('GeometryNodeSetShadeSmooth', ins={0: ico.outputs[0]})
    mt = n.add('GeometryNodeSetMaterial', ins={0: sm.outputs[0]}); mt.inputs[2].default_value = m
    grow = n.math('MULTIPLY', n.math('MULTIPLY', r, alive), n.step(age, 0., .06))
    flat = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', grow, 1.06), 1: n.math('MULTIPLY', grow, 1.06), 2: n.math('MULTIPLY', grow, n.math('MULTIPLY_ADD', r, -32., 1.))}).outputs[0]
    tilt = n.add('ShaderNodeCombineXYZ', ins={0: n.math('MULTIPLY', n.math('SINE', ph), .35), 1: n.math('MULTIPLY', n.math('COSINE', ph), .35)}).outputs[0]
    inst = n.add('GeometryNodeInstanceOnPoints', ins={'Points': pts.outputs[0], 'Instance': mt.outputs[0], 'Rotation': tilt, 'Scale': flat})
    g.links.new(inst.outputs[0], n.add('NodeGroupOutput').inputs[0])
    for i, v in enumerate(swell):
        ride.outputs[0].default_value = float(v); ride.outputs[0].keyframe_insert('default_value', frame=i + 1)
        roof.outputs[0].default_value = float(c['surf'][i, 0]); roof.outputs[0].keyframe_insert('default_value', frame=i + 1)
    ob.modifiers.new('Rise', 'NODES').node_group = g
    first = float(t[np.flatnonzero(c['h'] < 0)[0]]) if (t := c['t']) is not None else 0
    show(ob, [(first - .2, 24)])
    return ob


# ---------------------------------------------------------------- fish

def fish_mesh():
    """A 15 cm baitfish: +x nose to tail."""
    ns, m = 46, 22
    s = np.linspace(0, 1, ns)
    hh = np.interp(s, [0, .04, .14, .30, .48, .70, .86, .92, 1], [.02, .30, .68, .98, 1., .62, .24, .20, .20]) * .0195
    ww = hh * np.interp(s, [0, .2, .5, .9, 1], [.75, .62, .52, .35, .05])
    a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    V = np.stack([np.broadcast_to(s[:, None] * .122, (ns, m)), ww[:, None] * np.cos(a), hh[:, None] * np.sin(a) * np.where(np.sin(a) > 0, .9, 1.08)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(ns - 1), np.arange(m), indexing='ij')
    A, B = (i * m + j).ravel(), (i * m + (j + 1) % m).ravel()
    F = [np.stack([A, B, B + m, A + m], 1)]
    V = [V]; base = ns * m

    def blade(pts):
        nonlocal base
        p = np.array(pts, float)
        V.append(np.c_[p[:, 0], np.zeros(len(p)), p[:, 1]])
        q = len(p) // 2
        F.append(np.array([[base + k, base + k + 1, base + 2 * q - 2 - k, base + 2 * q - 1 - k] for k in range(q - 1)]))
        base += len(p)
    blade([(.114, .003), (.128, .012), (.150, .026), (.148, .022), (.132, .004), (.124, 0)])
    blade([(.114, -.003), (.128, -.012), (.150, -.026), (.148, -.022), (.132, -.004), (.124, 0)])
    blade([(.046, .016), (.054, .028), (.066, .024), (.070, .015), (.060, .015), (.052, .015)])
    blade([(.076, -.012), (.082, -.022), (.092, -.018), (.094, -.008), (.088, -.008), (.080, -.010)])
    return np.concatenate(V), np.concatenate(F)


def fish(coll, c):
    v, f = fish_mesh()
    m, n, out = shark.material('Baitfish')
    p = n.attr('orig', True)
    x, y, z = n.add('ShaderNodeSeparateXYZ', ins={0: p}).outputs
    side = n.step(z, .004, .013)
    col = n.mix(side, (.42, .46, .46), (.035, .055, .060))
    eye = n.vmath('LENGTH', n.vmath('SUBTRACT', n.vmath('MULTIPLY', p, (1, 0, 1)), (.013, 0, .002)), out=1)
    col = n.mix(n.step(eye, .0036, .0028), col, (.01, .01, .01))
    b = n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': col, 'Metallic': n.step(z, .010, 0., 0., .65), 'Roughness': .32})
    n.put(out.inputs[0], veil(n, b.outputs[0], col, 'Fish Seen'))
    rng = np.random.default_rng(21)
    N = 38
    t0, t1 = T.SCHOOL
    ts = np.arange(round(t0 * T.FPS), round(t1 * T.FPS) + 1) / T.FPS
    # They cruise in out of the far haze on the right, then drift across.
    far = T.curve((12.0, 13.5), (13.4, 9.0), (14.6, 4.6), (15.8, 1.3), (17.0, 0), (24, 0))(ts)
    centre = np.stack([.75 - .34 * (ts - 17) + .60 * far, 2.75 - .05 * (ts - 17) + .80 * far, -4.30 - .26 * (ts - 17) - .02 * far], 1)
    home = rng.normal(0, 1, (N, 3)) * [.62, .55, .30]
    ph = rng.uniform(0, 7, (N, 3)); fr = rng.uniform(.5, 1.2, (N, 3))
    lag = rng.uniform(0, .16, N) + np.linalg.norm(home - [1.2, .8, -.6], axis=1) * .05
    # They bolt up and away from the deep water ahead and below.
    away = home * [.8, .6, .9] + rng.normal(0, .35, (N, 3)) + [-.55, -.15, .75]
    away /= np.linalg.norm(away, axis=1, keepdims=True)
    for k in range(N):
        me = bpy.data.meshes.new('Fish'); ob = mesh_object('Fish', v, f, m, coll)
        attribute(ob, 'orig', v)
        size = rng.uniform(1.1, 1.75)
        w = np.clip(v[:, 0] / .15, 0, 1) ** 1.8 * .017
        ob.shape_key_add(name='Basis')
        for q in range(2):
            sk = ob.shape_key_add(name=f'bend{q}')
            co = v.copy(); co[:, 1] += w * (np.sin(v[:, 0] * 34) if q else np.cos(v[:, 0] * 34))
            sk.data.foreach_set('co', co.astype(np.float32).ravel()); sk.slider_min = -2; sk.slider_max = 2
        tau = np.maximum(ts - T.SCATTER - lag[k], 0)
        run = rng.uniform(1.9, 3.0) * (tau - (1 - np.exp(-tau * 7)) / 7)
        P = centre + home[k] + .07 * np.sin(ts[:, None] * fr[k] * 2 + ph[k]) + away[k] * run[:, None]
        V_ = np.gradient(P, 1 / T.FPS, axis=0)
        for q in range(3):
            V_[:, q] = np.convolve(np.pad(V_[:, q], 2, 'edge'), np.ones(5) / 5, 'valid')
        beat = np.cumsum(3.2 + 9 * np.clip(tau * 6, 0, 1) * np.exp(-tau * .8)) / T.FPS + rng.random()
        amp = .55 + .9 * np.clip(tau * 6, 0, 1) * np.exp(-tau * .8)
        ob.rotation_mode = 'QUATERNION'; ob.scale = (size,) * 3
        prev = None
        for i, tt in enumerate(ts):
            fr_ = round(tt * T.FPS) + 1
            d = Vector(V_[i] * [1, 1, .6]).normalized()
            q = d.to_track_quat('-X', 'Z')
            if prev is not None:
                if prev.dot(q) < 0:
                    q.negate()
                # Even a startled fish needs a few frames to whip round.
                q = prev.slerp(q, min(1., np.radians(17) / max(prev.rotation_difference(q).angle, 1e-6)))
            prev = q
            ob.location = P[i]; ob.rotation_quaternion = q
            ob.keyframe_insert('location', frame=fr_); ob.keyframe_insert('rotation_quaternion', frame=fr_)
            for j, fn in enumerate((np.cos, np.sin)):
                sk = ob.data.shape_keys.key_blocks[f'bend{j}']; sk.value = float(amp[i] * fn(2 * np.pi * beat[i])); sk.keyframe_insert('value', frame=fr_)
        show(ob, [(t0, t1)])


def show(ob, spans):
    ob.hide_render = ob.hide_viewport = True
    for k in ('hide_render', 'hide_viewport'):
        ob.keyframe_insert(k, frame=1)
    for a, b in spans:
        for on, fr in ((False, round(a * T.FPS) + 1), (True, round(b * T.FPS) + 2)):
            ob.hide_render = ob.hide_viewport = on
            for k in ('hide_render', 'hide_viewport'):
                ob.keyframe_insert(k, frame=fr)


# ---------------------------------------------------------------- shark

def shark_action(coll, c):
    rig, parts = shark.build(coll, wrap=lambda n, sh: veil(n, sh, None, 'Shark Seen'))
    pos = np.c_[c['xy'], c['z']]
    rig.rotation_mode = 'QUATERNION'
    prev, log = None, []
    for fr in range(1, T.FRAMES + 1):
        t = (fr - 1) / T.FPS
        s = T.shark(t, pos[fr - 1])
        if s is None:
            continue
        f = Vector(s['fwd'])
        q = f.to_track_quat('-X', 'Z')
        q = Matrix.Rotation(np.radians(s['roll']), 3, f).to_quaternion() @ q
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        prev = q
        rig.rotation_quaternion = q
        rig.location = Vector(s['at']) - q @ Vector(s['anchor'])
        rig.keyframe_insert('location', frame=fr); rig.keyframe_insert('rotation_quaternion', frame=fr)
        shark.pose(rig, s['phase'], s['amp'], s['jaw'], 0., s['pec'], s['lift'], s['bite'], s['feather'])
        for b in rig.pose.bones:
            b.keyframe_insert('rotation_quaternion', frame=fr)
        rig.pose.bones['maxilla'].keyframe_insert('location', frame=fr)
        log.append([fr, *rig.location, *(rig.location + q @ Vector((2.2, 0, 0)))])
    np.save(CACHE / 'shark_path.npy', np.array(log))
    spans = [T.PASS, (T.ATTACK, 24)]
    for p in parts:
        show(p, spans)
    return rig


# ---------------------------------------------------------------- goggles

def goggles(coll, cam):
    """The mask frame as seen from inside. Viewport only: the film adds its soft, defocused version afterwards."""
    def opening(x, y):
        d = ((np.abs(x) / .998) ** 3.4 + (np.abs(y + .004) / .562) ** 3.4) ** (1 / 3.4) * .562 - .562
        nose = .185 - np.hypot(x * .86, y + .665)
        hh = np.maximum(.10 - np.abs(d - nose), 0) / .10
        return np.maximum(d, nose) + hh * hh * .025
    a = np.linspace(0, 2 * np.pi, 240, endpoint=False)
    lo, hi = np.zeros(240), np.full(240, 1.6)
    for _ in range(40):
        mid = (lo + hi) / 2
        inside = opening(np.cos(a) * mid, np.sin(a) * mid) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    e = .034
    rings = [(1.00, -1.00), (1.015, -.97), (1.04, -1.00), (1.07, -.99), (1.10, -1.03), (1.9, -1.10)]
    V = np.concatenate([np.stack([np.cos(a) * lo * k * e * .9 * -z, np.sin(a) * lo * k * e * .9 * -z, np.full(240, z * e)], 1) for k, z in rings])
    i, j = np.meshgrid(np.arange(len(rings) - 1), np.arange(240), indexing='ij')
    A, B = (i * 240 + j).ravel(), (i * 240 + (j + 1) % 240).ravel()
    m, n, out = shark.material('Goggle Rubber')
    n.put(out.inputs[0], n.add('ShaderNodeBsdfPrincipled', ins={'Base Color': (.006, .007, .008, 1), 'Roughness': .38}).outputs[0])
    m.diffuse_color = (.008, .009, .010, 1)
    ob = mesh_object('Goggles', V, np.stack([A, B, B + 240, A + 240], 1), m, coll)
    ob.parent = cam
    ob.hide_render = True
    return ob


# ---------------------------------------------------------------- put together

def settings(sc, samples=96):
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'GPU'; sc.cycles.samples = samples; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02
    sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.max_bounces = 7; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 3; sc.cycles.transmission_bounces = 6; sc.cycles.transparent_max_bounces = 8
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 1.5; sc.cycles.sample_clamp_direct = 6
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .22; sc.render.motion_blur_position = 'CENTER'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = T.W, T.H, 100
    sc.render.fps = T.FPS; sc.frame_start, sc.frame_end = 1, T.FRAMES
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 2.0
    sc.render.use_persistent_data = False


def build(sc, rebuild=False, with_shark=True):
    root = bpy.data.collections.new('Below the Swell'); sc.collection.children.link(root)
    def sub(name):
        k = bpy.data.collections.new(name); root.children.link(k); return k
    settings(sc)
    state_tree(); fog_tree(); sky_tree(); world(sc)
    s = sea(sub('Sea'))
    cam, c = camera(sc, sub('Swimmer'), s, rebuild)
    goggles(cam.users_collection[0], cam)
    key_state(c)
    bubbles(sub('Bubbles'), c)
    fish(sub('Fish'), c)
    if with_shark:
        shark_action(sub('Shark'), c)
    # Mesh time was moved around while reading the surface.
    sc.frame_set(1)
    return cam


def gpu():
    if 'cycles' not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module='cycles')
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'HIP'; p.get_devices_for_type('HIP')
    for d in p.devices:
        d.use = d.type == 'HIP'
    return any(d.use for d in p.devices)
