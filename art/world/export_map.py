"""Export the canal-up minimap and its camera hit areas from the Blender scene."""
import argparse
import json
import random
from pathlib import Path
import sys

import bpy
from mathutils import Vector

# Metres in the scene become 10 drawing units. The export has a transparent margin.
X0, Y1 = -9.44, 23.74
WIDTH, HEIGHT = 160, 292
SPOTS = {
    'back-yard': (-4.0, 16.0),       # the lawn
    'sun-shades': (4.4, 10.4),       # back corner by the screens and the Cube
    'energy': (-3.2, 5.6),           # roof edge between garage and house
    'side-yard': (4.6, 4.4),         # the dining pergola
    'car': (-4.85, -0.8),            # on the edge of the car and the driveway
    'main-overview': (2.2, -2.7),    # the front, by the right-hand pears (the front-yard view was dropped)
}
LABELS = {'main-overview': 'Main overview', 'car': 'Car', 'energy': 'Energy',
          'back-yard': 'Back yard', 'side-yard': 'Side yard', 'sun-shades': 'Sun shades'}
HIT = 28    # largest tap radius in drawing units; shrinks where spots sit close together
ART = 'minimap.png?v=6'  # raster of minimap.svg at 4x; raise the version when it changes
INK = '#28312f'
EDGE = '#d1d1b9'


def bounds(name):
    obj = bpy.data.objects[name]
    points = [obj.matrix_world @ Vector(vertex) for vertex in obj.bound_box]
    return tuple(op(point[axis] for point in points) for op in (min, max) for axis in (0, 1))


def rect(box, fill, stroke='none', pen=0, radius=0):
    x, y, right, top = box
    return (f'<rect x="{x:.3f}" y="{y:.3f}" width="{right-x:.3f}" height="{top-y:.3f}" '
            f'rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{pen}"/>')


def path(d, fill='none', stroke='none', pen=0):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{pen}"/>'


def surface_rects(name, rim=None):
    """The two cap triangles of a slab or module have the same XY bounds."""
    obj = bpy.data.objects[name]
    mesh = obj.data
    paint = mesh.color_attributes['Paint'].data
    boxes = set()
    for face in mesh.polygons:
        if rim is not None:
            if face.material_index != 0:
                continue
            rgb = paint[face.loop_start].color_srgb
            if tuple(round(v * 255) for v in rgb[:3]) != rim:
                continue
        elif abs(face.normal.z) < .999:
            continue
        verts = [obj.matrix_world @ mesh.vertices[i].co for i in face.vertices]
        box = tuple(round(op(v[k] for v in verts), 3) for op in (min, max) for k in (0, 1))
        if min(box[2] - box[0], box[3] - box[1]) > .3:
            boxes.add(box)
    return sorted(boxes)


def symbol(name, box, rotate=0):
    x, y, right, top = box
    return (f'<g transform="translate({(x+right)/2:.3f} {(y+top)/2:.3f}) '
            f'scale({(right-x)/2:.3f} {(top-y)/2:.3f}) rotate({rotate})">'
            f'<use href="#{name}" xlink:href="#{name}"/></g>')


def waterfront(left, right, street, bank, water):
    _, lawn, _, _ = bounds('Bank and lawn')
    a, landing, b, step_end = bounds('Stone steps from lawn')
    _, _, _, edge = bounds('Continuous timber landing')
    chair = bounds('Adirondack chair')
    # The bank cuts back into the lawn between the two hornbeams.
    bay = f'M{left} {bank}H{a-.065}V{step_end}H{b+.065}V{bank}H{right}V{edge}H{left}Z'
    art = [
        rect((left, street, right, bank), '#aaa89a'),
        rect((left, lawn, right, bank), 'url(#lawn)'),
        # Broad, low-contrast mowing stripes stay quiet at dashboard size.
        rect((left, lawn, right, bank), 'url(#grass)'),
        path(f'M{left} {lawn}h.68v{bank-lawn-.72}H{a-.10}v.72H{left}Z', '#657960'),
        path(f'M{right} {lawn}h-.34v{bank-lawn-.60}H{b+.10}v.60H{right}Z', '#64785f'),
        rect((left, bank, right, water), '#536e70'),
        rect((left, edge, right, water), 'url(#current)'),
        rect((left, edge, right, edge+.14), '#3a5152'),
        path(bay, '#b39f81', '#4d5147', .09),
        path(bay, 'url(#boards)'),
        path(f'M{left} {edge-.11}H{right}', stroke='#d3c5a6', pen=.09),
        rect((a, landing, b, step_end), '#989b90', '#555f56', .06),
    ]
    for i in range(3):
        y = landing + i*(step_end-landing)/3
        art.append(path(f'M{a} {y}H{b}', stroke='#d0cfc0', pen=.075))
    rng = random.Random(4812)
    for start, end in ((left+.18, a-.12), (b+.12, right-.18)):
        for i in range(round((end-start)/.40)):
            x = start + i*.40 + rng.uniform(-.07, .07)
            y = bank-.36 + rng.uniform(-.09, .09)
            size = rng.uniform(.21,.32)
            art.append(symbol('border-sprig',(x-size,y-size,x+size,y+size),rng.randrange(180)))
    steps = bounds('Timber steps to water')
    art += [rect(steps, '#a5977c', '#48534c', .065), rect(steps, 'url(#boards)')]
    for x in (-1.81, 1.81):
        art.append(rect((x-.45, 18.99, x+.45, 21.05), '#e0d9c4', '#676e61', .065, .075))
        art.append(path(f'M{x + (.27 if x>0 else -.27)} 19.11v1.82 M{x-.3} 19.69h.60 M{x-.3} 20.35h.60',
                        stroke='#97998a', pen=.055))
    art += [rect((-.43,19.74,.43,20.45),'#d0cbb8','#737769',.055,.035),
            rect(chair,'#a29479','#626857',.07,.10)]
    return art


def architecture():
    x, y, right, top = bounds('Overlapping roof tiles')
    ridge = (x+right)/2
    garage = bounds('Garage roof coping and ballast')
    gx, gy, gr, gt = garage
    terrace = bounds('Garden terrace paving')
    vx, vy, vr, vt = bounds('Veranda frame and glass')
    px, py, pr, pt = bounds('side pergola')
    art = [
        rect((terrace[0],terrace[1],terrace[2],12.40),'#b6b7a9'),
        rect((terrace[0],terrace[1],terrace[2],12.40),'url(#paving)'),
        rect((-4.2,12.40,3.6,terrace[3]),'#a4a99b','#727e70',.05),
        rect((px,py,pr,pt),'#a6a69a'), rect((px,py,pr,pt),'url(#paving)'),
        rect(bounds('Pergola dining furniture'),'#7d7866',INK,.065,.09),
        rect((px+.08,1.08,pr-.12,7.53),'#8f8b77','#5d655b',.09),
        rect((px+.08,1.08,pr-.12,7.53),'url(#pergola)'),
        rect((-6.70,10.05,-4.55,11.99),'#8c9082',radius=.05),
        rect((-6.82,10.12,-4.67,12.08),'#7a8377','#4c5a50',.085,.06),
        path('M-5.77 10.19v1.82',stroke='#a3ad9c',pen=.065),
        rect((vx,vy,vr,vt),'url(#glass)',INK,.13),
        path(f'M{vx+.6} {vy+.16}l1.22 1.77h.52l-1.22 -1.77z M.38 {vy+.16}l1.22 1.77h.22L.60 {vy+.16}z',
             '#b4c3b4'),
    ]
    for i in range(1,6):
        xx = vx + i*(vr-vx)/6
        art.append(path(f'M{xx} {vy}V{vt}', stroke='#4e635e', pen=.085))
    art += [
        path(f'M{vx+.11} {vt-.12}H{vr-.11}', stroke='#c1ccc0', pen=.075),
        rect((gx+.24,gy-.33,gr+.24,gt-.33),'#777a6d',radius=.055),
        rect(garage,'#8b8e82',INK,.14,.045),
        rect((gx+.14,gy+.15,gr-.14,gt-.15),'#9d9e91','#c2c2b0',.075),
        rect((x+.30,y-.33,right+.30,top-.33),'#77796c',radius=.04),
        rect((x,y,right,top),'#676f69',INK,.17,.035),
        rect((ridge,y+.08,right-.08,top-.08),'url(#pitch)'),
        rect((ridge,y+.08,right-.08,top-.08),'url(#roofCourses)'),
    ]
    garage_array = 'Garage roof and PV' if 'Garage roof and PV' in bpy.data.objects else 'garage closed'
    for name in (garage_array,'driveway roof PV','opposite roof PV'):
        rim = (120,131,139) if name=='driveway roof PV' else (76,85,94)
        for l, f, r, b in surface_rects(name, rim):
            # Oversize the joint slightly so individual panels survive downsampling.
            art.append(rect((l+.018,f+.018,r-.018,b-.018),'url(#silicon)','#8c9b95',.055,.025))
    art += [
        rect(bounds('Outdoor unit'),'#bbbcb0','#586259',.04),
        '<circle cx="-1.82" cy=".143" r=".105" fill="#b7baac" stroke="#444e48" stroke-width=".045"/>',
        path(f'M{ridge} {y+.04}V{top-.04}', stroke='#c1c1aa', pen=.12),
        path(f'M{x+.05} {top-.04}H{right-.05} M{right-.08} {top-.1}V{y+.1}',stroke='#a3aa96',pen=.07),
    ]
    return art


def vegetation():
    art = []
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        name = obj.name
        if not name.startswith(('Flowering pear','Dock hornbeam','Fence tree','Garden hornbeam','Street corner tree')):
            continue
        box = bounds(name)
        x, y, right, top = box
        cx, cy = (x+right)/2, (y+top)/2
        pear = name.startswith('Flowering pear')
        if pear:
            art.append(rect((cx-.55,cy-.55,cx+.55,cy+.55),'#897660',INK,.065))
        angle = sum(map(ord,name)) * 29 % 360
        art.append(symbol('tree-shadow',(x+.20,y-.27,right+.20,top-.27),angle))
        art.append(symbol('pear' if pear else 'canopy',box,angle))
    return art


def artwork(car_at_home=True):
    left, street, right, bank = bounds('Diorama foundation')
    water = bounds('Canal water surface')[3]
    car = bounds('Tesla')
    # Chamfer just the outside corners of the plot, like the bezel of a game map.
    corner = .52
    edge = (f'M{left+corner} {water}H{right-corner}L{right} {water-corner}V{street+corner}'
            f'L{right-corner} {street}H{left+corner}L{left} {street+corner}V{water-corner}Z')
    symbols = Path(__file__).with_name('minimap-symbols.svg').read_text()
    art = waterfront(left,right,street,bank,water)
    for box in surface_rects('Broad driveway slabs'):
        art.append(rect(box,'#d7d4be','#8f9383',.055,.025))
    art += [
        path('M2.6 -4.25H5.55V.43Q4.67 .53 4.12 -.65C3.68 -1.5 4.66 -2.22 3.27 -2.87Q2.62 -3.13 2.6 -4.25Z','#7c8b70'),
        path('M-2.66 -4.53H5.37Q5.68 -4.53 5.68 -4.22V.69',stroke='#46594b',pen=.64),
        path('M-2.66 -4.45H5.37Q5.58 -4.45 5.58 -4.22V.69',stroke='#73856b',pen=.34),
    ]
    art += architecture() + vegetation()
    if car_at_home:
        art.append(symbol('highland',car))
    return '\n'.join([
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{WIDTH*4}" height="{HEIGHT*4}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title">',
        '<title id="title">House and gardens, from the driveway to the canal</title>',
        symbols, f'<defs><clipPath id="lot"><path d="{edge}"/></clipPath>', '</defs>',
        f'<g transform="translate({-X0*10:g} {Y1*10:g}) scale(10 -10)" stroke-linejoin="round" stroke-linecap="round">',
        path(edge,INK,INK,.43), '<g clip-path="url(#lot)">', *art, '</g>',
        path(edge,stroke=EDGE,pen=.105), '</g></svg>\n',
    ])


def interactive_map():
    out = [f'<svg class="hm" viewBox="0 0 {WIDTH} {HEIGHT}" xmlns="http://www.w3.org/2000/svg" '
           'role="group" aria-label="House map">',
           f'<image class="hm-art" href="{ART}" width="{WIDTH}" height="{HEIGHT}" aria-hidden="true"/>',
           # A tap between the spots goes to the main overview.
           f'<rect class="hm-bg" width="{WIDTH}" height="{HEIGHT}" role="button" tabindex="0" aria-label="Main overview"/>',
           f'<rect class="hm-focus" x="1" y="1" width="{WIDTH-2}" height="{HEIGHT-2}" rx="7"/>']
    for view, (x, y) in SPOTS.items():
        nearest = min(((x - a) ** 2 + (y - b) ** 2) ** .5 for v, (a, b) in SPOTS.items() if v != view)
        hit = round(min(HIT, nearest * 10 / 2 - 1), 1)
        out.append(f'<g class="hm-spot" data-view="{view}" role="button" tabindex="0" aria-label="{LABELS[view]}" '
                   f'transform="translate({(x-X0)*10:.1f} {(Y1-y)*10:.1f})"><title>{LABELS[view]}</title>'
                   f'<circle class="hm-hit" r="{hit}"/><circle class="hm-ring" r="13"/><circle class="hm-dot" r="6"/></g>')
    return ''.join(out) + '</svg>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Player map.js output path')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    svg_path = args.output.with_name('minimap.svg')
    svg_path.write_text(artwork())
    svg_path.with_name('minimap-away.svg').write_text(artwork(car_at_home=False))
    args.output.write_text('// Generated from house.blend by art/world/export_map.py.\n'
                           + 'const houseMap = ' + json.dumps({'svg': interactive_map()}) + ';\n')
    print(f'Wrote {svg_path} and {args.output}')


main()
