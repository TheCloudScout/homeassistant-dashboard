"""Seasoned, split billets stacked in the open steel rack beside the kamado."""

import math
import random
from pathlib import Path

import geometry as g

PREFIX = 'Split log '
# The build uses this chart to give each billet one of the photographed cut faces.
sections = {}
ENDS = ('BD9F7B', 'CFB58D', 'BDA786', 'D5BB94', 'AE9271', 'BFA17C', 'CAB294')
SPLITS = ('BEA07A', 'B29671', 'C6AD88', 'A98F70')
BARK = ('605345', '6C6355', '73634F', '524B40', '827660', '625846')


def seam(row, x):
    # Adjacent courses share this uneven contact surface, so pieces rest on each other.
    return .15 + row*.086 + (.020*math.sin(11*x+row*.7)+.008*math.sin(23*x-row*.49)) * min(row, 1)


def billet(index, row, left, right, front, rng):
    name = f'{PREFIX}{index:03d}'
    g.group(name)
    form = rng.random()
    corner = rng.uniform(.09, .30)
    bark_edges = set()
    if form < .38:
        # A piece from the outside of a stem retains a curved shoulder of bark.
        radius = rng.uniform(.37, .82)
        profile = [(corner*.3, .01), (.98, rng.uniform(.03, .17))]
        for i in range(7):
            a = math.pi*i/12
            profile.append((.99-radius+radius*math.cos(a), .99-radius+radius*math.sin(a)))
        bark_edges.update(range(2, 8))
        profile.extend(((rng.uniform(.02, .13), .96), (.005, corner)))
    elif form < .48:
        # Thin, pointed wedges slip between the heavier splits.
        profile = [(corner, .01), (.99, rng.uniform(.02,.16)),
                   (rng.uniform(.75,.98), rng.uniform(.80,.98)),
                   (rng.uniform(.49,.65), .99), (.015, rng.uniform(.16,.42))]
    else:
        # Heartwood splits on flat, angled planes. Leave the sharp corners visible.
        profile = [(rng.uniform(.01,.13), .01), (.99, rng.uniform(.02,.19)),
                   (rng.uniform(.78,.97), .99), (rng.uniform(.01,.21), rng.uniform(.85,.99))]
    turn = rng.randrange(4)
    for _ in range(turn):
        profile = [(1-v,u) for u,v in profile]
    section = []
    for u,v in profile:
        x = left+(right-left)*u
        z = (1-v)*seam(row,x)+v*seam(row+1,x)
        section.append((x,z))
    cx,cz = (sum(p[k] for p in section)/len(section) for k in (0,1))
    # Leaning cut planes and differing lengths expose the bark and split flanks.
    rake,cant = rng.uniform(-.24,.24),rng.uniform(-.19,.19)
    length = rng.uniform(.37,.47)
    drift = rng.uniform(-.008,.008),rng.uniform(-.009,.009)
    bow = rng.uniform(-.005,.005)
    def point(x,z,t):
        return (x+t*drift[0]+bow*math.sin(math.pi*t),
                front-t*length+(x-cx)*rake+(z-cz)*cant, z+t*drift[1])
    layers = [[point(x,z,t) for x,z in section] for t in (0,.28,.67,1)]
    end,split,bark = rng.choice(ENDS),rng.choice(SPLITS),rng.choice(BARK)
    n = len(section)
    for t, rim in ((0,layers[0]),(1,layers[-1])):
        face = rim.copy()
        for i in bark_edges | {(i+1)%n for i in bark_edges}:
            x,z = section[i]
            face[i] = point(cx+.94*(x-cx),cz+.94*(z-cz),t)
        hub = point(cx,cz,t)
        for i in range(n):
            j = (i+1)%n
            a,b = face[i],face[j]
            g.tri(hub,b if t==0 else a,a if t==0 else b,0,end)
            if i in bark_edges:
                g.quad(rim[i],rim[j],b,a,2,bark)
            elif face[i]!=rim[i]:
                g.tri(rim[i],rim[j],a,2,bark)
            elif face[j]!=rim[j]:
                g.tri(rim[i],rim[j],b,2,bark)
    for i in range(n):
        j = (i+1)%n
        tint = rng.choice((bark,bark,rng.choice(BARK))) if i in bark_edges else split
        for fore,back in zip(layers,layers[1:]):
            g.quad(fore[i],fore[j],back[j],back[i],2,tint)
    sections[name] = (left,right,seam(row,cx),seam(row+1,cx),rng.randrange(24),rng.randrange(4))


def stack_firewood():
    rng = random.Random(1539)
    g.group('Firewood rack')
    # Folded metal sides, a roof, and a raised shelf. Both ends of the stack breathe.
    for x in (5.06, 5.764):
        g.box(x, .995, .076, x+.024, 1.552, 1.86, '494844')
        g.box(x-.003, 1.528, .077, x+.030, 1.553, 1.86, '514E48')
    g.box(5.054, .990, 1.836, 5.794, 1.558, 1.863, '554F48')
    g.box(5.063, 1.000, .092, 5.782, 1.544, .148, '4E4C46')
    for x in (5.066, 5.722):
        g.box(x, 1.002, .075, x+.057, 1.526, .105, '3F403C')
    index = 0
    for row in range(19):
        count = rng.choice((6,7,7,8))
        weights = [rng.uniform(.59,1.42) for _ in range(count)]
        edge = 5.085
        for weight in weights:
            width = .675*weight/sum(weights)
            index += 1
            billet(index,row,edge+.0008,edge+width-.0008,rng.uniform(1.48,1.587),rng)
            edge += width


def timber_material(name, end):
    import bpy
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    surface = nodes['Principled BSDF']
    surface.inputs['Roughness'].default_value = .88
    tint = nodes.new('ShaderNodeVertexColor')
    tint.layer_name = 'Paint'
    tint.location = (-460,180)
    surface.location = (360,90)
    nodes['Material Output'].location = (670,90)
    if end:
        coord = nodes.new('ShaderNodeUVMap')
        coord.uv_map = 'Log section'
        coord.location = (-890,-120)
        sample = nodes.new('ShaderNodeTexImage')
        sample.location = (-590,-120)
        # Twenty-four clean patches from the end faces in the owner's IMG_1539 rack photo.
        path = Path(__file__).parent/'textures/firewood-endgrain.jpg'
        sample.image = bpy.data.images.load(str(path),check_existing=True)
        sample.image.pack()
        link(coord.outputs['UV'],sample.inputs['Vector'])
        grain = sample.outputs['Color']
    else:
        coord = nodes.new('ShaderNodeTexCoord')
        stretch = nodes.new('ShaderNodeVectorMath')
        coord.location = (-970,-120)
        stretch.location = (-770,-120)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (83, 4, 83)
        link(coord.outputs['Object'], stretch.inputs[0])
        fibre = nodes.new('ShaderNodeTexNoise')
        fibre.location = (-550,-120)
        fibre.inputs['Scale'].default_value = 2.8
        fibre.inputs['Detail'].default_value = 3.6
        link(stretch.outputs[0], fibre.inputs['Vector'])
        grain = fibre.outputs['Fac']
    mix = nodes.new('ShaderNodeMixRGB')
    mix.location = (-100,160)
    mix.blend_type = 'MIX' if end else 'MULTIPLY'
    mix.inputs[0].default_value = .86 if end else .48
    link(tint.outputs['Color'], mix.inputs[1])
    link(grain, mix.inputs[2])
    link(mix.outputs[0], surface.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-90,-120)
    bump.inputs['Strength'].default_value = .16 if end else .34
    bump.inputs['Distance'].default_value = .0014 if end else .003
    link(grain, bump.inputs['Height'])
    link(bump.outputs[0], surface.inputs['Normal'])
    return mat


def finish_log(obj):
    import numpy as np
    from mathutils import Matrix, Vector

    mesh = obj.data
    left,right,bottom,top,tile,turn = sections[obj.name]
    verts = np.empty(len(mesh.vertices)*3, dtype='f')
    mesh.vertices.foreach_get('co', verts)
    x, _, z = verts.reshape(-1, 3).T
    u = np.clip((x-left)/(right-left),.018,.982)
    v = np.clip((z-bottom)/(top-bottom),.018,.982)
    for _ in range(turn):
        u,v = 1-v,u
    coords = np.column_stack(((tile%6+u)/6,(3-tile//6+v)/4))
    indices = np.empty(len(mesh.loops), dtype='i')
    mesh.loops.foreach_get('vertex_index', indices)
    uv = mesh.uv_layers.new(name='Log section')
    uv.uv.foreach_set('vector', coords[indices].astype('f').ravel())
    mesh.materials[0] = timber_material('Sawn firewood end grain', True)
    mesh.materials[2] = timber_material('Split timber fibres and bark', False)
    # Give each loose log its own pivot for rearranging the stack in Blender.
    points = verts.reshape(-1, 3)
    pivot = Vector((points.max(axis=0)+points.min(axis=0))*.5)
    mesh.transform(Matrix.Translation(-pivot))
    obj.location = pivot
