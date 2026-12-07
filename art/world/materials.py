"""Shared Cycles materials. UVs are measured in metres on each face."""

from pathlib import Path

import bpy


SURFACES = ['Paint and trim', 'Hand-laid brick', 'Oiled timber', 'Slate tiles',
            'Foliage', 'Planting and grass', 'Stone and gravel', 'Window glass',
            'Canal water', 'Lamp glass', 'Photovoltaics', 'Tinted glass', 'Car enamel', 'Veranda roof glass',
            'Lounge upholstery', 'Lawn', 'Weathered deck boards']

# The four facade materials occupy slots 17 through 20.
TERRACE_STONE, CUBE_GLASS = 21, 22
GARDEN_SURFACES = {TERRACE_STONE: 'Fine grey terrace stone', CUBE_GLASS: 'Cube sliding safety glass'}


def control(socket, rig, prop, expression):
    """Reference a named property so the saved blend works without Python scripts."""
    driver = socket.driver_add('default_value').driver
    var = driver.variables.new()
    var.name = 'value'
    var.targets[0].id = rig
    var.targets[0].data_path = f'["{prop}"]'
    driver.expression = expression


def material(kind, rig):
    mat = bpy.data.materials.new(GARDEN_SURFACES[kind] if kind in GARDEN_SURFACES else SURFACES[kind])
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    surface = nodes.get('Principled BSDF')
    surface.location = (550, 80)
    nodes.get('Material Output').location = (850, 80)
    base = nodes.new('ShaderNodeVertexColor')
    base.layer_name = 'Paint'
    base.location = (-850, 220)
    uv = nodes.new('ShaderNodeTexCoord')
    uv.location = (-1050, -140)
    colour = base.outputs['Color']
    rough = {7:.25, 8:.2, 9:.22, 10:.39, 11:.19, 12:.26, 13:.23}.get(kind, .76)
    surface.inputs['Roughness'].default_value = rough
    surface.inputs['Metallic'].default_value = {8:.40, 10:.16, 11:.32, 12:.53, 13:.38}.get(kind, 0)

    def noise(scale, stretch):
        coords = nodes.new('ShaderNodeVectorMath')
        coords.location = (-830, -150)
        coords.operation = 'MULTIPLY'
        link(uv.outputs['UV'], coords.inputs[0])
        coords.inputs[1].default_value = stretch
        n = nodes.new('ShaderNodeTexNoise')
        n.location = (-600, -120)
        link(coords.outputs[0], n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = 3.5
        return n.outputs['Fac']

    def tint(first, second, mode, factor):
        mix = nodes.new('ShaderNodeMixRGB')
        mix.location = (-210, 240)
        mix.blend_type = mode
        mix.inputs[0].default_value = factor
        link(first, mix.inputs[1])
        if isinstance(second, tuple):
            mix.inputs[2].default_value = (*second, 1)
        else:
            link(second, mix.inputs[2])
        return mix.outputs[0]

    def ramp(texture, stops):
        node = nodes.new('ShaderNodeValToRGB')
        link(texture, node.inputs['Fac'])
        elements = node.color_ramp.elements
        for i,(position, rgb) in enumerate(stops):
            element = elements[i] if i < 2 else elements.new(position)
            element.position, element.color = position, (*rgb,1)
        return node.outputs['Color']

    def relief(texture, depth):
        bump = nodes.new('ShaderNodeBump')
        bump.location = (220, -160)
        bump.inputs['Strength'].default_value = .35
        bump.inputs['Distance'].default_value = depth
        link(texture, bump.inputs['Height'])
        link(bump.outputs['Normal'], surface.inputs['Normal'])

    samples = {
        1: ('brick', 1.22, 1.55, .23), 2: ('timber', .21, 1.85, .50),
        6: ('paving', .32, .55, .43), 15: ('lawn', 3.6, 5.3, .25),
        16: ('deck', 1, 1, .48), TERRACE_STONE: ('terrace', .29, .29, 1),
    }
    if kind in samples:
        name, width, length, strength = samples[kind]
        coords = nodes.new('ShaderNodeVectorMath')
        coords.operation = 'MULTIPLY'
        coords.inputs[1].default_value = (1/width,1/length,1)
        link(uv.outputs['UV'], coords.inputs[0])
        texture = nodes.new('ShaderNodeTexImage')
        texture.extension = 'MIRROR'
        texture.image = bpy.data.images.load(str(Path(__file__).parent/'textures'/(name+'.jpg')),
                                             check_existing=True)
        texture.image.pack()
        sample_uv = coords.outputs[0]
        if kind == TERRACE_STONE:
            # Break up mirrored repeats in the small photographic stone sample.
            drift = nodes.new('ShaderNodeTexNoise')
            drift.inputs['Scale'].default_value = 2.2
            drift.inputs['Detail'].default_value = 1
            link(uv.outputs['UV'],drift.inputs['Vector'])
            offset = nodes.new('ShaderNodeVectorMath')
            offset.operation = 'ADD'
            link(sample_uv,offset.inputs[0])
            link(drift.outputs['Color'],offset.inputs[1])
            sample_uv = offset.outputs[0]
        link(sample_uv, texture.inputs['Vector'])
        # Keep timber stain and the paving colour of each individual piece.
        colour = tint(texture.outputs['Color'], colour, 'MULTIPLY', strength)
        if kind == 15:
            colour = tint(colour, (.46,.56,.35), 'MULTIPLY', .64)
        relief(texture.outputs['Color'], {1:.016,2:.008,6:.009,15:.023,16:.0014,TERRACE_STONE:.0016}[kind])
    elif kind == CUBE_GLASS:
        clear = nodes.new('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value = (.955,.976,.969,1)
        reflection = nodes.new('ShaderNodeBsdfGlossy')
        reflection.inputs['Roughness'].default_value = .067
        fresnel = nodes.new('ShaderNodeFresnel')
        fresnel.inputs['IOR'].default_value = 1.52
        weight = nodes.new('ShaderNodeMapRange')
        control(weight.inputs['To Min'],rig,'Evening','.12 - .075 * value')
        link(fresnel.outputs[0],weight.inputs['Value'])
        mix = nodes.new('ShaderNodeMixShader')
        link(weight.outputs[0],mix.inputs[0])
        link(clear.outputs[0],mix.inputs[1])
        link(reflection.outputs[0],mix.inputs[2])
        # Clear safety glass transmits daylight into the Cube even at a grazing angle.
        paths = nodes.new('ShaderNodeLightPath')
        transmitted = nodes.new('ShaderNodeMixShader')
        link(paths.outputs['Is Shadow Ray'],transmitted.inputs[0])
        link(mix.outputs[0],transmitted.inputs[1])
        link(clear.outputs[0],transmitted.inputs[2])
        link(transmitted.outputs[0],nodes.get('Material Output').inputs['Surface'])
    elif kind == 13:
        glass = nodes.new('ShaderNodeBsdfTransparent')
        blend = nodes.new('ShaderNodeMixShader')
        blend.inputs[0].default_value = .16
        link(glass.outputs[0], blend.inputs[1])
        link(surface.outputs[0], blend.inputs[2])
        link(blend.outputs[0], nodes.get('Material Output').inputs['Surface'])
    elif kind == 14:
        cloth = noise(220, (1,1,1))
        relief(cloth,.0017)
        surface.inputs['Sheen Weight'].default_value = .28
    elif kind == 3:
        colour = tint(colour, noise(28,(1,1,1)), 'MULTIPLY', .34)
    elif kind in (4,5,8):
        # Wood grain runs along the planks. Ripples run along the dock.
        scale, stretch, depth = {2:(3.5,(15,1,1),.009), 4:(12,(1,1,1),.012),
            5:(13,(1,1,1),.036), 6:(33,(1,1,1),.014), 8:(2.3,(.55,7,1),.065)}[kind]
        grain = noise(scale, stretch)
        grain_color = ramp(grain, [(.23,(.24,.20,.18)),(.77,(1,1,1))])
        colour = tint(colour, grain_color, 'MULTIPLY', .70)
        relief(grain, depth)
    elif kind == 10:
        cell = nodes.new('ShaderNodeTexBrick')
        link(uv.outputs['UV'], cell.inputs['Vector'])
        cell.offset = 0
        cell.inputs['Scale'].default_value = 1
        cell.inputs['Brick Width'].default_value = .16
        cell.inputs['Row Height'].default_value = .16
        cell.inputs['Mortar Size'].default_value = .0015
        cell.inputs['Mortar'].default_value = (.20,.23,.25,1)
        link(colour, cell.inputs['Color1'])
        link(colour, cell.inputs['Color2'])
        colour = cell.outputs['Color']
        surface.inputs['Specular IOR Level'].default_value = .13
        surface.inputs['Metallic'].default_value = .05
    elif kind == 7:
        pane = nodes.new('ShaderNodeUVMap')
        pane.uv_map = 'Pane'
        axes = nodes.new('ShaderNodeSeparateXYZ')
        link(pane.outputs['UV'], axes.inputs[0])
        curtain = ramp(axes.outputs['X'], [(0,(.12,.076,.044)),(1,(.16,.09,.05)),
            (.12,(.67,.34,.12)),(.28,(.39,.24,.11)),(.33,(.095,.088,.074)),
            (.55,(.16,.12,.077)),(.68,(1,.54,.19)),(.86,(.53,.26,.087))])
        height = ramp(axes.outputs['Y'], [(0,(.15,.14,.13)),(1,(.6,.57,.52)),
                                           (.28,(.43,.40,.35)),(.60,(1,1,1))])
        warm = tint(curtain, height, 'MULTIPLY', 1)
        warm = tint(warm, noise(2.5,(15,.25,1)), 'MULTIPLY', .43)
        mix = nodes.new('ShaderNodeMixRGB')
        mix.location = (230, 260)
        control(mix.inputs[0], rig, 'Evening', 'value * 0.94')
        link(colour, mix.inputs[1])
        link(warm, mix.inputs[2])
        colour = mix.outputs[0]
        link(warm, surface.inputs['Emission Color'])
        control(surface.inputs['Emission Strength'], rig, 'Evening', 'value * 1.9')
    elif kind == 9:
        link(colour, surface.inputs['Emission Color'])
        control(surface.inputs['Emission Strength'], rig, 'Evening', '0.1 + value * 5.0')
    link(colour, surface.inputs['Base Color'])
    return mat
