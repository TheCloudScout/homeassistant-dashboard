"""Folded zinc gutters, rainheads and downpipes on the street and garden elevations."""

import math

import bpy

import geometry as g
from materials import SURFACES


ZINC = len(SURFACES) + 3
SHEET = 'C4C6C2'
HEM = 'D0D3CE'
BAND = 'A0A5A1'
GUTTER_X = 3.393
WIDTH = .091  # Half-width of the gutter, measured to the rolled edge.


def zinc_material():
    zinc = bpy.data.materials.new('Weathered sheet zinc')
    zinc.use_nodes = True
    tree = zinc.node_tree
    metal = tree.nodes['Principled BSDF']
    # The oxidised zinc body reflects diffuse light even under the dark eaves.
    metal.inputs['Metallic'].default_value = .47
    paint = tree.nodes.new('ShaderNodeVertexColor')
    paint.layer_name = 'Paint'
    tree.links.new(paint.outputs['Color'], metal.inputs['Base Color'])
    coords = tree.nodes.new('ShaderNodeTexCoord')
    patina = tree.nodes.new('ShaderNodeTexNoise')
    patina.inputs['Scale'].default_value = 27
    patina.inputs['Detail'].default_value = 2
    tree.links.new(coords.outputs['Object'], patina.inputs['Vector'])
    finish = tree.nodes.new('ShaderNodeMapRange')
    finish.inputs['To Min'].default_value = .33
    finish.inputs['To Max'].default_value = .55
    tree.links.new(patina.outputs['Fac'], finish.inputs['Value'])
    tree.links.new(finish.outputs['Result'], metal.inputs['Roughness'])
    return zinc


def join_rings(first, second, colour):
    for i in range(len(first)):
        j = (i+1) % len(first)
        g.quad(first[i], first[j], second[j], second[i], ZINC, colour)


def gutter(side, outlets):
    start, end = -.222, 10.218
    x = side*GUTTER_X
    splits = {start, end, sum(outlets)/2}
    for y in outlets:
        splits.update((y-.054, y, y+.054))
    splits = sorted(splits)

    def rim_z(y):
        return 5.348 + min(abs(y-outlet) for outlet in outlets)*.003

    def section(y, radius=WIDTH):
        return [(x+radius*math.cos(i*math.pi/12), y,
                 rim_z(y)-radius*math.sin(i*math.pi/12)) for i in range(13)]

    for a, b in zip(splits, splits[1:]):
        front, back = section(a), section(b)
        opening = any(abs((a+b)/2-y) < .054 for y in outlets)
        for i in range(12):
            if opening and 4 <= i < 8:
                continue
            g.quad(front[i], back[i], back[i+1], front[i+1], ZINC, SHEET)
        outer = 0 if side > 0 else 12
        g.beam(front[outer], back[outer], .011, HEM, ZINC, 12)
    for y in (start, end):
        edge = section(y)
        for p, q in zip(edge, edge[1:]):
            g.tri((x, y, rim_z(y)), p, q, ZINC, SHEET)
        g.beam(edge[0], edge[-1], .0045, HEM, ZINC, 8)
    for i in range(13):
        y = start+.29+i*.82
        # Soldered half-round hangers wrap the underside and return under the tiles.
        front, back = section(y-.011, WIDTH+.003), section(y+.011, WIDTH+.003)
        for j in range(12):
            g.quad(front[j], front[j+1], back[j+1], back[j], ZINC, BAND)
        inner = front[12 if side > 0 else 0][0]
        wall = side*3.17
        g.box(min(inner, wall), y-.011, rim_z(y)-.006,
              max(inner, wall), y+.011, rim_z(y)+.005, BAND, ZINC)
    for y in outlets:
        # A rectangular punched opening in the trough folds into a round nozzle.
        a, b = section(y-.054), section(y+.054)
        slot = a[4:9] + [section(y)[8]] + b[8:3:-1] + [section(y)[4]]
        tip = []
        for px, py, _ in slot:
            angle = math.atan2(py-y, px-x)
            tip.append((x+.049*math.cos(angle), y+.049*math.sin(angle), 5.19))
        join_rings(slot, tip, SHEET)


def downpipe(x, y, top, floor, radius, normal, brackets, colour=SHEET):
    nx, ny = normal
    g.beam((x,y,floor-.019), (x,y,top), radius, colour, ZINC, 24)
    # The socket sinks through the chippings, paving or flat-roof flashing.
    g.beam((x,y,floor-.020), (x,y,floor+.084), radius+.005, BAND, ZINC, 24)
    g.beam((x,y,floor+.077), (x,y,floor+.089), radius+.008, colour, ZINC, 24)
    for z in brackets:
        g.beam((x,y,z), (x,y,z+.030), radius+.005, BAND, ZINC, 24)
        g.beam((x,y,z+.025), (x,y,z+.034), radius+.006, colour, ZINC, 24)
        g.beam((x-nx*radius,y-ny*radius,z+.015),
               (x-nx*.12,y-ny*.12,z+.015), .012, BAND, ZINC, 8)


def garage_hopper():
    x, y = g.gx+.105, g.gy-.106
    def corners(z, rx, ry):
        return [(x-rx,y-ry,z),(x+rx,y-ry,z),(x+rx,y+ry,z),(x-rx,y+ry,z)]
    # A short rectangular scupper exits the parapet into the open rainhead.
    g.box(x-.065,y+.020,2.967, x+.065,g.gy+.012,3.003, SHEET, ZINC)
    base = corners(2.86,.040,.041)
    shoulder = corners(2.903,.080,.063)
    top = corners(3.016,.098,.077)
    join_rings(base, shoulder, BAND)
    join_rings(shoulder, top, SHEET)
    g.line(top+[top[0]], .007, HEM, ZINC, 8)
    downpipe(x,y,2.871,.017,.043,(0,-1),(.34,1.65,2.74))


def make_drainage():
    # Remove the blockout cylinders, including the rear pair and the solid eaves
    # that otherwise run through the new open gutters. The gable trim stays.
    def blockout_pipe(row):
        if row[9:12] == g.rgb('9A9D99'):
            return True
        return (row[9:12] == g.rgb(g.metal) and min(row[2:9:3]) > 5.24
                and min(abs(x) for x in row[:9:3]) > 3.22)
    g.groups['house'] = [row for row in g.groups['house'] if not blockout_pipe(row)]
    # The rear garage-side outlet lands on the flat roof, behind the outdoor unit.
    # Across the house the street-end pipe is just inside the pergola's end screen.
    for side, outlets in ((-1,(.105,8.49)), (1,(.906,9.91))):
        g.group('Driveway eave gutter' if side < 0 else 'Pergola eave gutter')
        gutter(side, outlets)
        for i, y in enumerate(outlets):
            x = side*3.271
            g.group(('Driveway wall' if side < 0 else 'Pergola wall')
                    + (' street downpipe' if i == 0 else ' canal downpipe'))
            g.line([(side*GUTTER_X,y,5.202), (side*GUTTER_X,y,5.161),
                    (x,y,5.045)], .049, SHEET, ZINC, 24)
            drop_to_roof = side < 0 and i == 1
            floor = 3.085 if drop_to_roof else (.019 if side < 0 else .045)
            brackets = (3.38,4.90) if drop_to_roof else (.35,1.74,3.32,4.90)
            # The end post and masonry shade the pipe visible from the dining table.
            colour = '777B78' if side > 0 and i == 0 else SHEET
            downpipe(x,y,5.063,floor,.049,(side,0),brackets,colour)
    g.group('Garage scupper and downpipe')
    garage_hopper()
