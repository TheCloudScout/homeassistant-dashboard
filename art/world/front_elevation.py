"""Street-facing masonry, window interiors, roof hardware and garage lighting."""

import math
import random

import bpy
from mathutils import Vector

import geometry as g
from drainage import make_drainage, zinc_material
from materials import control


# The builder appends the facade materials immediately after its shared palette.
GLASS, SOLAR, SHADE = 17, 18, 19
FRONT = [(-2.50, -1.85, .10, 2.23), (.03, 2.32, .17, 2.37),
         (-2.48, -1.66, 2.92, 4.79), (.16, 2.04, 2.92, 4.79),
         (-.25, .35, 6.45, 7.80)]
SIDE = [(.51, 1.43, .30, 2.21), (2.0, 2.51, 3.60, 5.0), (6.2, 6.71, 3.60, 5.0)]
SCONCES = (-7.32, -4.57)
SILL = 'BBB4A3'
SASH = 'D0C8B7'
BRICKS = ('8D5640', '84503F', '97634C', '9A5D46', '825343', '8B594B')


def front_materials(rig):
    glass = bpy.data.materials.new('Clear insulating glass')
    glass.use_nodes = True
    tree = glass.node_tree
    coat = tree.nodes['Principled BSDF']
    coat.inputs['Base Color'].default_value = (.065, .105, .12, 1)
    coat.inputs['Roughness'].default_value = .16
    coat.inputs['Metallic'].default_value = .30
    transparent = tree.nodes.new('ShaderNodeBsdfTransparent')
    transparent.inputs[0].default_value = (.95, .97, .985, 1)
    fresnel = tree.nodes.new('ShaderNodeFresnel')
    fresnel.inputs['IOR'].default_value = 1.48
    mix = tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(fresnel.outputs[0], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(coat.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes['Material Output'].inputs['Surface'])

    solar = bpy.data.materials.new('Monocrystalline silicon under tempered glass')
    solar.use_nodes = True
    tree = solar.node_tree
    coat = tree.nodes['Principled BSDF']
    colour = tree.nodes.new('ShaderNodeVertexColor')
    colour.layer_name = 'Paint'
    tree.links.new(colour.outputs['Color'], coat.inputs['Base Color'])
    coat.inputs['Roughness'].default_value = .44
    coat.inputs['Metallic'].default_value = .025
    coat.inputs['Specular IOR Level'].default_value = .045
    coat.inputs['IOR'].default_value = 1.22
    coat.inputs['Coat Weight'].default_value = .006
    coat.inputs['Coat Roughness'].default_value = .31

    shade = bpy.data.materials.new('Linen lamp shades')
    shade.use_nodes = True
    tree = shade.node_tree
    coat = tree.nodes['Principled BSDF']
    coat.inputs['Base Color'].default_value = (.80, .67, .50, 1)
    coat.inputs['Emission Color'].default_value = (1, .55, .22, 1)
    control(coat.inputs['Emission Strength'], rig, 'Evening', '1.8 * value')
    return [glass, solar, shade, zinc_material()]


class Wall:
    """Local x follows the facade, positive depth points into the building."""

    def __init__(self, side=False, y=0, opposite=False):
        self.side = side
        self.y = y
        self.opposite = opposite

    def point(self, u, d, z):
        x, y = (-3.175 + d, u) if self.side else (u, self.y + d)
        return (-x, 10-y, z) if self.opposite else (x, y, z)

    def box(self, u0, d0, z0, u1, d1, z1, colour, mat=0):
        a, b = self.point(u0, d0, z0), self.point(u1, d1, z1)
        g.box(*map(min, zip(a,b)), *map(max, zip(a,b)), colour, mat)

    def face(self, a, b, c, d, mat, colour):
        corners = [self.point(*p) for p in (a, b, c, d)]
        if self.side:
            corners.reverse()
        g.quad(*corners, mat, colour)

    def rail(self, a, b, radius, colour, n=9):
        g.beam(self.point(*a), self.point(*b), radius, colour, n=n)


def wall_with_openings(wall, start, end, top, spans, breaks=()):
    edges = sorted({start, end, *breaks, *(span[i] for span in spans for i in (0, 1))})
    for left, right in zip(edges, edges[1:]):
        middle = (left + right) / 2
        holes = sorted((low, high) for u, v, low, high in spans if u < middle < v)
        low = -.04
        for sill, head in holes:
            wall.face((left, 0, low), (right, 0, low), (right, 0, sill),
                      (left, 0, sill), 1, g.brick)
            low = head
        wall.face((left, 0, low), (right, 0, low), (right, 0, top(right)),
                  (left, 0, top(left)), 1, g.brick)


def surround(wall, left, right, low, high, rng):
    # A brick return, perimeter seal and recessed timber frame give each opening depth.
    for u in (left, right):
        wall.face((u, 0, low), (u, .19, low), (u, .19, high), (u, 0, high), 1, g.brick)
    wall.face((left, 0, high), (right, 0, high), (right, .20, high), (left, .20, high), 1, g.brick)
    wall.box(left-.06, -.09, low-.074, right+.06, .17, low+.004, SILL)
    wall.box(left-.049, -.105, low-.073, right+.049, -.089, low-.049, '958F82')
    head_height = .145
    wall.box(left-.055, -.006, high+.008, right+.055, .012, high+head_height, '766253')
    count = max(5, round((right-left+.11)/.078))
    width = (right-left+.11)/count
    for i in range(count):
        u = left-.055 + i*width
        wall.box(u+.003, -.014, high+.012, u+width-.003, 0, high+head_height,
                 rng.choice(BRICKS))
    # The face of the frame catches the sky, the glass sits a further 90 mm back.
    for u in (left-.012, right-.065):
        wall.box(u, .044, low, u+.077, .19, high, SASH)
    for z in (low, high-.068):
        wall.box(left+.064, .044, z, right-.064, .19, z+.068, SASH)
    # The narrow dark gasket remains visible between glass and painted wood.
    for u in (left+.062, right-.076):
        wall.box(u, .125, low+.064, u+.014, .165, high-.063, '474945')
    wall.face((left+.064,.142,low+.065), (right-.064,.142,low+.065),
              (right-.064,.142,high-.065), (left+.064,.142,high-.065), GLASS, 'C3D4CE')


def curtains(wall, a, b, depth, bottom, top, colour, pleats):
    prev = None
    for i in range(pleats*6+1):
        t = i/(pleats*6)
        fold = math.cos(math.tau*t*pleats)
        u = a + (b-a)*t
        d = depth + .049*fold
        edge = ((u, d, bottom+.012*fold), (u, d, top))
        if prev:
            wall.face(prev[0], edge[0], edge[1], prev[1], 14, colour)
        prev = edge


def table_lamp(wall, u, depth, base, size):
    xyz = lambda z: wall.point(u, depth, base+z*size)
    g.beam(xyz(0), xyz(.032), .10*size, '786348', n=16)
    g.beam(xyz(.03), xyz(.32), .025*size, 'A28A5F', n=12)
    g.beam(xyz(.27), xyz(.50), .17*size, 'EBD4A5', SHADE, 20, .12*size)


def plant(wall, u, d, z, scale, rng):
    point = lambda a, b, c: wall.point(u+a*scale, d+b*scale, z+c*scale)
    g.beam(point(0, 0, 0), point(0, 0, .22), .11*scale, '947053', 0, 12, .14*scale)
    for i in range(10):
        angle = i*2.4
        dx, dy = math.cos(angle), math.sin(angle)
        h = rng.uniform(.33, .59)
        reach = rng.uniform(.10,.20)
        tip = point(dx*reach, dy*reach, h)
        g.beam(point(0,0,.18), tip, .006*scale, '606645', n=4)
        middle = point(dx*reach*.58, dy*reach*.58, h+.025)
        one = point(dx*reach*.65-dy*.044, dy*reach*.65+dx*.044, h)
        two = point(dx*reach*.65+dy*.044, dy*reach*.65-dx*.044, h)
        root = point(dx*.04, dy*.04, h-.09)
        for a,b in ((one,middle),(middle,two)):
            g.tri(root, a, b, 0, '536341')
            g.tri(a, tip, b, 0, '67754D')


def room(wall, span, index, rng):
    left, right, low, high = span
    width = right-left
    depth = .98 if width < 1 else 1.48
    # Model the full reveals and a room bay deep enough to read from both sides.
    wall.box(left-.22,.18,low-.08,right+.22,depth+.04,low,'817362')
    wall.box(left-.22,.18,high,right+.22,depth+.04,high+.08,'C6BAA3')
    wall.box(left-.22,depth,low,right+.22,depth+.05,high,'B9AA93')
    wall.box(left-.27,.18,low,left-.21,depth+.04,high,'AD9B85')
    wall.box(right+.21,.18,low,right+.27,depth+.04,high,'B4A18A')
    if index in (0, 2, 6, 7):
        curtains(wall, left-.035, left+width*.47, .33, low+.06, high-.06, 'C0AA89', 3)
        curtains(wall, right-width*.16, right+.055, .36, low+.09, high-.06, 'AA957D', 2)
    else:
        curtains(wall, left-.06, left+width*.19, .37, low+.09, high-.04, 'BBAB94', 3)
        curtains(wall, right-width*.21, right+.09, .39, low+.07, high-.04, 'C4AE8D', 4)
    if index in (6, 7):
        # Partly lowered Venetian blinds on the two windows above the garage.
        for j in range(7 if index==6 else 4):
            z = high-.09-j*.052
            wall.face((left+.06,.287,z), (right-.06,.287,z),
                      (right-.06,.34,z+.023), (left+.06,.34,z+.023), 0, 'CBC3AC')
    if width > 1:
        mullion = left+width*.49
        wall.box(mullion-.027,.076,low+.055,mullion+.027,.181,high-.05,SASH)
    if index in (1, 3):
        # A shaded lamp, sideboard, a framed print and a plant sit at different depths.
        wall.box(left+width*.45, .69, low+.41, right+.13, 1.19, low+.48, '755546', 2)
        for u in (left+width*.48, right-.04):
            wall.box(u,.74,low,u+.043,.79,low+.43,'605448')
        table_lamp(wall, left+width*(.80 if index==1 else .66), .85,
                   low+.48, .90 if index==1 else 1.15)
        plant(wall, left+width*.21, .74, low, .90, rng)
        wall.box(left+width*.14,depth-.035,low+.87,left+width*.38,depth,low+1.24,'625444')
        wall.box(left+width*.14+.023,depth-.041,low+.90,left+width*.38-.023,depth-.031,low+1.21,'9F8F6A')
    else:
        wall.box(left+.03, .40, low+.028, right+.08, .95, low+.095, '97816A', 2)
        if index in (0, 4, 5, 7):
            plant(wall, left+width*.50, .45, low+.095, .85 if index==4 else .60, rng)
    if index in (2, 3):
        top = low+.91
        for u in (left-.065, right+.065):
            wall.rail((u,-.02,top),(u,-.24,top),.024,'3D3C39')
            wall.rail((u,-.23,low+.05),(u,-.23,top),.024,'343635')
        wall.rail((left-.078,-.23,top),(right+.078,-.23,top),.03,'55554F')
        wall.rail((left-.07,-.23,low+.08),(right+.07,-.23,low+.08),.021,'373B39')
        n = round(width/.125)
        for j in range(n+1):
            u = left+width*j/n
            wall.rail((u,-.224,low+.08),(u,-.224,top),.014,'393C3A',6)


def front_rooms():
    def old_face(row):
        x, y = row[0:9:3], row[1:9:3]
        # The original sash boxes project outside the solid shell on these two sides.
        if max(y) < 0 or max(abs(v) for v in y) < .00001:
            return True
        if max(abs(v+3.175) for v in x) < .00001:
            return True
        return max(x) <= -3.169 and min(x) >= -3.244 and min(y) >= 1.99 and max(y) <= 6.72

    g.groups['house'] = [r for r in g.groups['house'] if not old_face(r)]
    front, side = Wall(), Wall(side=True)
    g.group('Street and driveway masonry')
    # Include an edge at the apex when splitting the gable into strips.
    wall_with_openings(front,-3.175,3.175,lambda u: 9.18-abs(u)*3.73/3.175,FRONT,(0,))
    wall_with_openings(side, 0, 10, lambda u: 5.45, SIDE)
    rng = random.Random(403)
    for i, (wall, span) in enumerate([(front, s) for s in FRONT] + [(side, s) for s in SIDE]):
        g.group('Window sashes and brick reveals')
        surround(wall, *span, rng)
        g.group('Street rooms and French balconies')
        room(wall, span, i, rng)


def roof_edges():
    rows = g.groups['Overlapping roof tiles']
    remap = {g.rgb(a): g.rgb(b) for a,b in [('384047','424750'),('4D5054','57595D'),
             ('414448','454950'),('4E4C4A','515157'),('494948','4A4C52')]}
    g.groups['Overlapping roof tiles'] = [(*r[:9], *remap[r[9:12]], 3)
                                         if r[9:12] in remap else r for r in rows]
    rng = random.Random(521)
    g.group('Tiled verges and vent')
    for side in (-1, 1):
        # Cream fascia under the overhanging street gable, with a folded metal drip.
        eave, peak = (side*3.355,-.196,5.383), (0,-.196,9.321)
        g.quad(eave,peak,(0,-.196,9.125),(eave[0],-.196,5.187),0,'CEC7B8')
        g.quad((eave[0],-.196,5.187),(0,-.196,9.125),(0,.003,9.125),
               (eave[0],.003,5.187),0,'8C887D')
        for tile in range(14):
            d0, d1 = 3.355*tile/14, 3.355*(tile+1)/14
            def edge(d,y,h):
                return (side*d,y,9.32-d*3.94/3.355+h)
            colour = rng.choice(('52545B','55555A','484B50','58595B'))
            g.quad(edge(d0,-.217,.027),edge(d1,-.217,.045),edge(d1,-.097,.059),
                   edge(d0,-.097,.037),3,colour)
            g.quad(edge(d0,-.217,.027),edge(d1,-.217,.045),edge(d1,-.217,-.025),
                   edge(d0,-.217,-.037),3,'45464B')
    # A vent passes through a lead flashing at the exposed street verge.
    d, y = 1.82, .143
    z = 9.32-d*3.94/3.355
    def flashing(dd, yy):
        return (-dd, yy, 9.32-dd*3.94/3.355+.049)
    g.quad(flashing(d-.14,y-.11),flashing(d+.14,y-.11),flashing(d+.14,y+.13),
           flashing(d-.14,y+.13),0,'5D6062')
    g.beam((-d,y,z-.09),(-d,y,z+.38),.089,'737675',n=16)
    g.beam((-d,y,z+.35),(-d,y,z+.43),.096,'555C5F',n=16)
    g.beam((-d,y,z+.435),(-d,y,z+.458),.115,'888A86',n=16,r2=.089)


def solar_module(corners, rng, main_array=False):
    a, b, _, d = (Vector(c) for c in corners)
    # Choose the short side for six columns, and the long side for the cell strings.
    if (b-a).length > (d-a).length:
        b, d = d, b
    u, v = b-a, d-a
    width, length = u.length, v.length
    normal = u.cross(v).normalized()
    if normal.z < 0:
        normal.negate()

    def pt(x,y,h):
        return tuple(a+u*x+v*y+normal*h)
    def patch(x0,y0,x1,y1,h,mat,col):
        g.quad(pt(x0,y0,h),pt(x1,y0,h),pt(x1,y1,h),pt(x0,y1,h),mat,col)

    # Move the entire extrusion clear of the crests on the pantiles. Keep the existing footprint.
    base = .034 if max(c[2] for c in corners) > 5 else .001
    top = base+.041
    for p,q in (((0,0),(1,0)),((1,0),(1,1)),((1,1),(0,1)),((0,1),(0,0))):
        g.quad(pt(*p,base),pt(*q,base),pt(*q,top),pt(*p,top),0,'52616A')
    # Give the large array a distinct aluminium rim around each six-column cell grid.
    rim = .025 if main_array else .018
    patch(0,0,1,1,top,0,'78838B' if main_array else '4C555E')
    inset_x, inset_y = rim/width, rim/length
    patch(inset_x,inset_y,1-inset_x,1-inset_y,top+.001,0,'4C5967')
    cols = 6
    rows = max(6, round(length/(width/cols)))
    left, bottom = (inset_x+.012/width), (inset_y+.012/length)
    dx,dy = (1-2*left)/cols,(1-2*bottom)/rows
    facet = rng.choice(('3A4B70','394B6D','405170','364C70','3C4C6D','394C6D'))
    for i in range(cols):
        for j in range(rows):
            x0,y0 = left+i*dx+.003/width,bottom+j*dy+.003/length
            x1,y1 = left+(i+1)*dx-.003/width,bottom+(j+1)*dy-.003/length
            # Clipped cell corners reveal the graphite backing between the silicon wafers.
            cx,cy = .009/width, .009/length
            points = [(x0+cx,y0),(x1-cx,y0),(x1,y0+cy),(x1,y1-cy),
                      (x1-cx,y1),(x0+cx,y1),(x0,y1-cy),(x0,y0+cy)]
            points = [pt(x,y,top+.0019) for x,y in points]
            for k in range(1, len(points)-1):
                g.tri(points[0],points[k],points[k+1],SOLAR,facet)
    for i in range(cols):
        x = left+(i+.5)*dx
        patch(x-.0016/width,bottom,x+.0016/width,1-bottom,top+.0023,SOLAR,'87929C')
    # Sparse cross-connects are visible over the length of the module.
    for j in range(2,rows,2):
        y = bottom+j*dy
        patch(left,y-.0030/length,1-left,y+.0030/length,top+.0024,SOLAR,'8F9BA4')


def arrays():
    rng = random.Random(532)
    del g.groups['Solar frame lips']
    for name in ('driveway roof PV','opposite roof PV','garage closed'):
        rows = g.groups[name]
        frames = [r for r in rows if r[12] == 0 and r[9:12] == g.rgb('91A3AE')]
        g.groups[name] = [r for r in rows if r[12] != 10 and r[9:12] != g.rgb('91A3AE')]
        g.group(name)
        for first,second in zip(frames[::2],frames[1::2]):
            corners = [first[:3],first[3:6],first[6:9],second[6:9]]
            if name == 'driveway roof PV':
                # Leave space for the vent flashing and several columns of verge tiles.
                corners = [(x, y+.32*(9.86-y)/9.74, z) for x,y,z in corners]
                # Set a visible joint between all nine modules across the slope.
                mid = (min(p[1] for p in corners)+max(p[1] for p in corners))/2
                corners = [(x, y+(.009 if y<mid else -.009), z) for x,y,z in corners]
            solar_module(corners,rng,main_array=name=='driveway roof PV')

    g.group('Garage roof coping and ballast')
    x0,x1,y0,y1 = -7.68,-3.12,g.gy-.06,10.08
    # Each folded perimeter has four mitres. Overlapping solid edge strips leave
    # black coplanar faces at the corners immediately above the rainhead.
    for overhang,low,high,colour in [(0,3.05,3.148,'626D73'),(.009,3.148,3.169,'899296')]:
        outer = [(x0-overhang,y0-overhang),(x1+overhang,y0-overhang),
                 (x1+overhang,y1+overhang),(x0-overhang,y1+overhang)]
        inner = [(x0+.083+overhang,y0+.082+overhang),(x1-.075-overhang,y0+.082+overhang),
                 (x1-.075-overhang,y1-.075-overhang),(x0+.083+overhang,y1-.075-overhang)]
        for i in range(4):
            j = (i+1) % 4
            a,b,c,d = outer[i],outer[j],inner[j],inner[i]
            g.quad((*a,low),(*b,low),(*b,high),(*a,high),0,colour)
            g.quad((*c,low),(*d,low),(*d,high),(*c,high),0,colour)
            g.quad((*a,high),(*b,high),(*c,high),(*d,high),0,colour)
            g.quad((*d,low),(*c,low),(*b,low),(*a,low),0,colour)
    g.box(x0+.071,y0+.072,3.08,x1-.071,y1-.072,3.085,'646259')
    length = 10-g.gy
    depth = length*(.915-.076-2*.046)/3
    tents = [(g.gy+length*.076+j*(depth+length*.046),
              g.gy+length*.076+j*(depth+length*.046)+depth) for j in range(3)]
    gravel = ('928A77','767470','A19787','6F6A64','ADA18D','585C59','787368','978D7F')
    for _ in range(11000):
        x, y = rng.uniform(x0+.083,x1-.083), rng.uniform(y0+.083,y1-.083)
        if -7.23 < x < -3.60 and any(a+.06 < y < b-.06 for a,b in tents):
            continue
        r=rng.uniform(.011,.032)
        base = [(x-r,y-r*.4,3.086),(x+r*.5,y-r*.7,3.086),
                (x+r,y+r*.4,3.086),(x-r*.2,y+r,3.086)]
        tip=(x+r*.13,y,3.086+r*.64)
        col=rng.choice(gravel)
        for a,b in zip(base,base[1:]+base[:1]):
            g.tri(a,b,tip,0,col)
    g.group('Garage tent mounting rails')
    for low,high in tents:
        centre = (low+high)/2
        for x in (-7.23,-5.415,-3.60):
            g.box(x-.034,low-.043,3.09,x+.034,high+.043,3.111,'666D6D')
            g.line([(x,low,3.172),(x,centre,3.343),(x,high,3.172)],.025,'788384',n=6)
            for y in (low+.10,high-.10):
                g.box(x-.053,y-.072,3.089,x+.053,y+.072,3.13,'6A6B65')


def garage_face():
    gy = g.gy
    def front_row(r):
        y,z = r[1:9:3],r[2:9:3]
        return min(y) >= gy-.14 and max(y) <= gy+.171 and max(z) <= 2.941
    g.groups['garage closed'] = [r for r in g.groups['garage closed'] if not front_row(r)]
    g.group('Garage doors and jambs')
    wall = Wall(y=gy)
    main = (-7.05,-4.78,.10,2.36)
    entry = (-4.34,-3.48,.11,2.30)
    # Return the front brickwork to the outer edge of the cutaway wall. Its face
    # sits just proud of the shell's end grain, visible next to the downpipe.
    wall_with_openings(Wall(y=gy-.003),g.gx-.025,-3.17,lambda u: 2.94,[main,entry])
    for left,right,low,high in (main,entry):
        wall.box(left,0,low,left+.052,.17,high,'696057')
        wall.box(right-.052,0,low,right,.17,high,'696057')
        wall.box(left,.003,high-.052,right,.17,high,'62594E')
        wall.box(left-.036,-.036,low-.066,right+.036,.19,low,'958A7C',6)
    left,right,low,high = main
    wall.box(left+.042,.112,low,right-.042,.15,high-.045,'585752')
    clear = high-low-.048
    for i in range(9):
        z = low+i*clear/9
        col = 'C2BEB3' if i%3 else 'C9C5B9'
        wall.box(left+.055,.075,z+.009,right-.055,.115,z+clear/9-.006,col)
        wall.box(left+.055,.071,z+clear/9-.021,right-.055,.094,z+clear/9-.009,'D0C9BC')
    wall.box(left+.055,.070,low,right-.055,.115,low+.021,'575B56')
    left,right,low,high = entry
    pane_left,pane_right,pane_sill,pane_head = left+.135,left+.435,.78,2.02
    col = 'C3BDB1'
    # Four real leaves around the inset vision panel leave the garage visible through the glass.
    for u,v,z,h in [(left+.06,pane_left,low+.04,high-.06),(pane_right,right-.06,low+.04,high-.06),
                    (pane_left,pane_right,low+.04,pane_sill),(pane_left,pane_right,pane_head,high-.06)]:
        wall.box(u,.066,z,v,.124,h,col)
    for u in (pane_left,pane_right-.029):
        wall.box(u,.062,pane_sill,u+.029,.12,pane_head,SASH)
    for z in (pane_sill,pane_head-.028):
        wall.box(pane_left,.063,z,pane_right,.12,z+.028,SASH)
    wall.face((pane_left,.091,pane_sill),(pane_right,.091,pane_sill),
              (pane_right,.091,pane_head),(pane_left,.091,pane_head),GLASS,'B4C4BD')
    # A frosted privacy screen is set back from the outer pane.
    wall.box(pane_left+.015,.204,pane_sill+.01,pane_right-.015,.209,pane_head,'736B5C')
    handle=right-.19
    wall.box(handle-.018,.040,.92,handle+.018,.068,1.065,'66685F')
    wall.rail((handle,.042,1.035),(handle,-.014,1.035),.013,'787970')
    wall.rail((handle,-.014,1.035),(handle-.096,-.014,1.035),.014,'9B9C90')
    wall.box(left-.075,-.18,.015,right+.074,.012,.072,'A89D8C',6)
    wall.box(left-.08,-.55,.026,right+.07,-.19,.049,'464542')
    g.group('Garage facade sconces')
    for x in SCONCES:
        z = 1.79
        wall.box(x-.082,-.04,z-.098,x+.082,.008,z+.098,'403E39')
        wall.box(x-.048,-.126,z-.048,x+.048,-.024,z+.048,'55554E')
        g.beam((x,gy-.145,z-.116),(x,gy-.145,z+.116),.082,'4D5050',n=18)
        for direction in (-1,1):
            a=z+direction*.113
            b=z+direction*.123
            g.beam((x,gy-.145,a),(x,gy-.145,b),.084,'77786E',n=18)
            g.beam((x,gy-.145,b),(x,gy-.145,b+direction*.0015),.061,'F3CF90',9,18)
    g.group('Outdoor unit')
    # Outdoor unit on the rear part of the side wall, as seen over the garage roof.
    side=Wall(side=True)
    side.box(8.05,-.35,3.29,8.91,-.035,3.85,'B6B4A8')
    side.box(8.11,-.355,3.33,8.67,-.349,3.81,'747970')
    for i in range(9):
        z=3.345+i*.05
        side.box(8.13,-.367,z,8.65,-.344,z+.019,'A9ADA3')
    for u in (8.16,8.78):
        side.box(u,-.36,3.25,u+.044,-.04,3.295,'7B807C')


def make_front_elevation():
    front_rooms()
    roof_edges()
    arrays()
    garage_face()
    make_drainage()


def front_lighting(col, rig, light):
    for i,x in enumerate(SCONCES):
        z, y = 1.79, g.gy-.145
        # The two old spherical washes are now the optics of actual downlights.
        lamp = bpy.data.objects.get(f'Garden pool {i+1}')
        eye = (x,y,z-.133)
        target = (x,y+.16,z-1.13)
        if lamp:
            lamp.location = eye
            lamp.rotation_euler = (Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
            lamp.data.type = 'SPOT'
            down = lamp.data
        else:
            down = light(col,rig,f'Garage downlight {i+1}','SPOT',eye,(1,.60,.27),0,34,.025,target)
        down.shadow_soft_size = .025
        down.spot_size, down.spot_blend = math.radians(88), .64
        up = light(col,rig,f'Garage uplight {i+1}','SPOT',(x,y,z+.133),(1,.62,.33),
                   0,16,.024,(x,y+.15,z+.98))
        up.spot_size,up.spot_blend = math.radians(69), .66

    front, side = Wall(), Wall(side=True)
    for i, (wall, span) in enumerate([(front,s) for s in FRONT] + [(side,s) for s in SIDE]):
        a,b,low,high = span
        # A soft practical outside the viewing angle lights the fabric and room surfaces.
        eye = wall.point(a+(b-a)*.76, .63, high-.26)
        look = wall.point(a+(b-a)*.27, .96, low+.61)
        watts = (13, 39, 19, 32, 18, 18, 15, 16)[i]
        light(col,rig,f'Window room {i+1}','AREA',eye,(1,.52,.22),0,watts,.34,look)
