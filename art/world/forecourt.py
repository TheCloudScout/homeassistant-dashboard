"""Street planting, folded weathering-steel tubs and aggregate paving, in metres."""

import math
import random

import geometry as g
from plot_layout import LEFT, RIGHT
from tree_details import between, leaf, offset, open_tree, shoot


STREET = -4.90
TREE_Y = -3.02
FOLIAGE = 4
STONE = 6
HEDGE = ('516E31', '64823B', '718E40', '7D9546', '8FA348', '9DAC54')
SEDGE = ('56663D', '798753', '8D9A68', '9AA574', 'ADB18A', '929270')


def grasses(x, y, floor, radius, height, rng, count, colors=SEDGE):
    """A close crown of long arched sedge blades, including shorter inner shoots."""
    for j in range(count):
        yaw = j*2.39996+rng.uniform(-.50, .50)
        co, si = math.cos(yaw), math.sin(yaw)
        t = rng.random()
        dist = radius*(.22+.91*t)*rng.uniform(.79,1.10)
        h = height*(1.19-.45*t)*rng.uniform(.69,1.12)
        width = rng.uniform(.0055,.011)*height/.35
        stem = (x+co*t*.044, y+si*t*.044, floor)
        last = None
        col = rng.choice(colors)
        for advance, up, taper in ((0,0,.47),(.18,.66,1),(.54,1,.72),(.79,.92,.40),(1,.76-.70*t,0)):
            p = offset(stem,dist*advance*co,dist*advance*si,h*up)
            edge = (offset(p, -si*taper*width, co*taper*width),
                    offset(p, si*taper*width, -co*taper*width))
            if last:
                if taper:
                    g.quad(last[0], last[1], edge[1], edge[0], FOLIAGE, col)
                else:
                    g.tri(last[0], last[1], p, FOLIAGE, col)
            last = edge


def tub(x, number):
    y = TREE_Y
    rng = random.Random(133+number)
    g.group('Weathering steel pear planters')
    # An inset toe and returned top flange make a thin folded sheet with a
    # highlight around the planting opening. The soil sits below the steel lip.
    g.box(x-.49,y-.49,.015,x+.49,y+.49,.077,'633B2A')
    for outer, inner in (((-.55,-.55),(-.519,-.519)),
                         ((.55,-.55),(.519,-.519)),
                         ((.55,.55),(.519,.519)),
                         ((-.55,.55),(-.519,.519))):
        a, b = outer
        # Each side occupies a single continuous sheet between its folded corners.
        c,d = -b,a
        ox,oy = inner
        ix,iy = -oy,ox
        g.quad((x+a,y+b,.065),(x+c,y+d,.065),(x+c,y+d,.591),(x+a,y+b,.591),0,'A05D3E')
        g.quad((x+a,y+b,.591),(x+c,y+d,.591),(x+ix,y+iy,.595),(x+ox,y+oy,.595),0,'BD8261')
        g.quad((x+ox,y+oy,.595),(x+ix,y+iy,.595),(x+ix,y+iy,.555),(x+ox,y+oy,.555),0,'85482C')
    g.group('Pear planter soil and uplights')
    g.box(x-.52, y-.52, .52, x+.52, y+.52, .554, '494037', 5)
    lens = (x+.22,y-.23,.64)
    g.beam((lens[0],lens[1],.554),lens,.052,'454540',0,12)
    g.oval(*lens,.041,.041,.013,'FFDF9A',9,10,3)
    g.group('Grasses beneath the pears')
    for ix in range(4):
        for iy in range(4):
            xx=x+(ix-1.5)*.252+rng.uniform(-.038,.038)
            yy=y+(iy-1.5)*.252+rng.uniform(-.038,.038)
            if math.hypot(xx-lens[0],yy-lens[1]) < .21:
                continue
            grasses(xx,yy,.552,rng.uniform(.19,.29),rng.uniform(.13,.23),rng,53)


def hedge():
    rng = random.Random(4717)
    # A rounded corner keeps the upper and lower courses continuous around the return.
    # The driveway-side return wraps the first pear tub and ends before the paving.
    line = [(-2.82,-2.14),(-2.82,-4.20)]
    for step in range(1,8):
        a = math.pi + math.pi*step/14
        line.append((-2.49+.33*math.cos(a), -4.20+.33*math.sin(a)))
    line.append((5.37,-4.53))
    for step in range(1,8):
        a = -math.pi/2 + math.pi*step/14
        line.append((5.37+.31*math.cos(a), -4.22+.31*math.sin(a)))
    line.append((5.68,.69))
    stations = []
    for start,end in zip(line,line[1:]):
        length = math.dist(start,end)
        count = max(1,round(length/.105))
        for i in range(count):
            stations.append(between(start,end,i/count))
    stations.append(line[-1])
    # Rounded shoulders and a gently wavering shear line over a darker interior.
    profile = [(-.235,.045),(-.273,.16),(-.277,.37),(-.265,.63),(-.240,.78),
               (-.176,.845),(0,.857),(.169,.846),(.236,.79),(.258,.60),
               (.269,.38),(.258,.15),(.214,.045)]
    rows = []
    for i,p in enumerate(stations):
        prev,next_ = stations[max(0,i-1)],stations[min(len(stations)-1,i+1)]
        dx,dy = next_[0]-prev[0],next_[1]-prev[1]
        length=math.hypot(dx,dy)
        nx,ny=-dy/length,dx/length
        flutter = .017*math.sin(i*.18) + .013*math.sin(i*.47)
        ring = []
        for u,z in profile:
            d = u+rng.uniform(-.016,.016)
            h = z+flutter*z+rng.uniform(-.015,.015)
            ring.append((p[0]+nx*d,p[1]+ny*d,h))
        rows.append(ring)
    deep = ('3C532A','435B2D','4A622F','506934','536C32')
    g.group('Clipped street hedge')
    def surface(a,b,c,d):
        face_color = rng.choice(deep)
        g.quad(a,b,c,d,5,face_color)
        area = (math.dist(a,b)+math.dist(c,d))*(math.dist(a,d)+math.dist(b,c))*.25
        # Lift the leaf bases clear of the trim line, especially on the side
        # facing the street. The hedge then reads as leaves at grazing angles.
        ab = tuple(q-p for p,q in zip(a,b))
        ad = tuple(q-p for p,q in zip(a,d))
        normal = (ab[1]*ad[2]-ab[2]*ad[1],ab[2]*ad[0]-ab[0]*ad[2],ab[0]*ad[1]-ab[1]*ad[0])
        norm = math.sqrt(sum(q*q for q in normal)) or 1
        for i in range(max(1,round(area*126))):
            t,s = rng.random(),rng.random()
            p = between(between(a,b,t),between(d,c,t),s)
            p = offset(p,*(q*.013/norm for q in normal))
            heading = rng.uniform(0,math.tau)
            hue = rng.choice(HEDGE[:4] if p[2]<.24 else HEDGE)
            for k in range(6):
                angle = heading+k*2.40
                blade = rng.uniform(.032,.059)
                stem = offset(p,.027*math.cos(angle),.027*math.sin(angle),rng.uniform(-.015,.018))
                leaf(stem,angle,blade,blade*.31,rng.uniform(.010,.054),
                     hue if k%3 else rng.choice(HEDGE))
    for a,b in zip(rows,rows[1:]):
        for j in range(len(profile)-1):
            # Counterclockwise around the outside when seen down the axis.
            surface(a[j],b[j],b[j+1],a[j+1])
    for row in (rows[0],rows[-1]):
        for j in range(5):
            surface(row[j],row[j+1],row[-j-2],row[-j-1])
        g.tri(row[5],row[6],row[7],5,rng.choice(deep))


def stone_rect(x1,y1,x2,y2,top,color):
    # A 9 mm chamfer catches a narrow grazing highlight above the gravel.
    cut = .009
    lower = [(x1,y1,.017),(x2,y1,.017),(x2,y2,.017),(x1,y2,.017)]
    rim = [(x,y,top-.006) for x,y,z in lower]
    cap = [(x1+cut,y1+cut,top),(x2-cut,y1+cut,top),
           (x2-cut,y2-cut,top),(x1+cut,y2-cut,top)]
    g.quad(*cap,STONE,color)
    for j in range(4):
        k=(j+1)%4
        g.quad(lower[j],lower[k],rim[k],rim[j],STONE,color)
        g.quad(rim[j],rim[k],cap[k],cap[j],STONE,color)


def gravel_chip(x,y,r,rng):
    yaw = rng.uniform(0,math.tau)
    z = .020
    color = rng.choice(('4D5052','605F5A','646264','737476','79716A','897F6F',
                        '7C7974','93877D','AD9D85','99958D','9B8A77','B1A898'))
    ring = []
    for k in range(5):
        a=yaw+math.tau*k/5
        reach=r*rng.uniform(.80,1.13)
        ring.append((x+math.cos(a)*reach,y+math.sin(a)*reach*.76,z+.001*rng.random()))
    cap = (x+r*.16,y-r*.17,z+r*rng.uniform(.36,.72))
    for i,p in enumerate(ring):
        g.tri(p,ring[(i+1)%5],cap,STONE,color)


def hardscape():
    rng = random.Random(67122)
    g.group('Forecourt gravel')
    # Continue the same aggregate around the house entrance and the pear tubs.
    for bounds in ((LEFT+.04,STREET,RIGHT-.04,-.045),(LEFT+.04,-.045,-3.18,g.gy),(3.17,-.045,RIGHT-.04,.78)):
        x1,y1,x2,y2=bounds
        g.box(x1,y1,-.043,x2,y2,.019,'817D73',STONE)
    g.group('Broad driveway slabs')
    left, right = -8.09, -3.30
    depth, joint = .766, .210
    rows = [-4.74 + i*(depth+joint) for i in range(7)]
    slabs = [(left,y,right,y+depth) for y in rows]
    # The fourth row continues behind the pear planters, with the very same joints.
    path_y = rows[3]
    for i in range(6):
        x = right + joint + i*(.89+joint)
        slabs.append((x,path_y,x+.89,path_y+depth))
    for rect in slabs:
        stone_rect(*rect,.044+rng.uniform(-.001,.001),
                   rng.choice(('A49D92','ABA498','A59E94','A6A198','ABA6A0')))
    g.group('Loose driveway chippings')
    for i in range(21000):
        x,y=rng.uniform(LEFT+.01,RIGHT-.01),rng.uniform(STREET+.01,g.gy)
        if y >= -.045 and x > -3.18:
            continue
        if any(l-.009<x<r+.009 and f-.009<y<b+.009 for l,f,r,b in slabs):
            continue
        if any(abs(x-xx)<.56 and abs(y-TREE_Y)<.56 for xx in g.pear_positions):
            continue
        gravel_chip(x,y,rng.uniform(.008,.019),rng)


def border_plants():
    rng = random.Random(7074)
    g.group('Street corner planting bed')
    boundary=[(2.75,-4.21),(3.43,-4.25),(5.50,-4.23),(5.55,-3.62),(5.47,.42),
              (5.11,.45),(4.59,.20),(4.31,-.19),(4.02,-.69),(3.96,-1.16),
              (4.04,-1.82),(3.92,-2.35),(3.45,-2.73),(2.86,-2.98),(2.60,-3.39)]
    for i,p in enumerate(boundary):
        q=boundary[(i+1)%len(boundary)]
        g.tri((*p,.034),(*q,.034),(4.62,-2.52,.043),5,'554D3F')
    g.group('Front border grasses and lavender')
    for x,y in ((-2.62,-2.25),(-2.56,-3.65),(-2.31,-3.81),(-2.12,-3.93),
                (2.69,-3.44),(2.84,-3.87),(3.12,-3.36),(3.43,-3.72),
                (3.74,-3.30),(4.05,-3.82),(4.37,-3.34),(4.68,-3.62),
                (4.91,-2.81),(5.16,-2.21),(5.05,-1.60),(5.08,-.93)):
        grasses(x,y,.02,rng.uniform(.24,.42),rng.uniform(.30,.53),rng,72)
    # Silvery-green fine-leaved grasses spill over the curving bed around the tree.
    for x,y in ((4.01,-3.05),(4.27,-2.98),(4.58,-3.10),(4.81,-2.98),(5.13,-3.04),
                (4.51,-2.60),(4.98,-2.46),(4.21,-2.25),(4.41,-1.98),(4.83,-1.89),
                (4.25,-1.36),(4.55,-.79),(4.86,-.52),(5.20,-.20),(5.26,.10)):
        grasses(x,y,.041,rng.uniform(.21,.38),rng.uniform(.25,.47),rng,65,
                ('748254','8E9A69','9CA17B','B3AF85','A4A578'))
    for x,y in ((2.81,-3.54),(3.10,-3.64),(3.46,-3.41),(3.77,-3.67),
                (4.24,-3.40),(4.63,-3.65),(5.15,-1.17)):
        for j in range(25):
            a=j*2.39996
            dx,dy=math.cos(a),math.sin(a)
            spread=rng.uniform(.06,.28)
            p=(x+dx*spread,y+dy*spread,rng.uniform(.27,.53))
            h=rng.uniform(.048,.086)
            g.tri((x-.009,y,.045),(x+.009,y,.045),p,FOLIAGE,'798669')
            shoot(p,offset(p,.010*dx,.010*dy,h),.010,.003,
                  rng.choice(('84768D','8C7C99','9D88A2','726478')),4, FOLIAGE)


def make_forecourt():
    """Rebuild only the street-facing planting and paving after add_plot()."""
    # Old front twigs, floating blossom, planter blocks and tiles occupied these
    # same locations. Leave the detailed pergola, lawn and canal plantings intact.
    for name in ('Leaf sprays','planting'):
        g.groups[name] = [r for r in g.groups[name] if max(r[1:9:3]) > .15]
    g.groups.pop('Pear blossom',None)
    g.groups['ground and hardscape'] = [r for r in g.groups['ground and hardscape']
                                        if min(r[1:9:3]) > g.gy+.02]
    hardscape()
    hedge()
    for i,(x,scale) in enumerate(zip(g.pear_positions,(.968,1.039,1.006))):
        tub(x,i)
        g.group('Flowering pear '+str(i+1))
        open_tree(x, TREE_Y, .554, 3.05*scale, .71, 8115+247*i, flowering=True)
    g.group('Street corner tree')
    open_tree(4.63, -1.26, .04, 4.45, 1.09, 9103)
    border_plants()


def _linear(hex_color):
    rgb = g.rgb(hex_color)
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb)+(1,)


def _surface(name):
    """Packed-free, metre-scaled materials usable from every camera stop."""
    import bpy

    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    bsdf = nodes.get('Principled BSDF')
    bsdf.location = (640,90)
    nodes.get('Material Output').location=(930,90)
    coord = nodes.new('ShaderNodeTexCoord')
    coord.location=(-1040,120)
    vector = coord.outputs['Object']
    paint = nodes.new('ShaderNodeVertexColor')
    paint.layer_name='Paint'
    paint.location=(-250,420)

    def noise(scale, detail, xy, position):
        coords=vector
        if xy:
            n=nodes.new('ShaderNodeVectorMath')
            n.operation='MULTIPLY'
            n.location=(position[0]-200,position[1])
            link(coords,n.inputs[0])
            n.inputs[1].default_value=xy
            coords=n.outputs[0]
        n=nodes.new('ShaderNodeTexNoise')
        n.location=position
        link(coords,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']

    def colors(val, stops,position):
        n=nodes.new('ShaderNodeValToRGB')
        n.location=position
        link(val,n.inputs['Fac'])
        elements=n.color_ramp.elements
        for i,(t,s) in enumerate(stops):
            e=elements[i] if i<2 else elements.new(t)
            e.position=t
            e.color=_linear(s)
        return n.outputs['Color']

    def mix(a,b,weight,mode,position):
        n=nodes.new('ShaderNodeMixRGB')
        n.location=position
        n.blend_type=mode
        n.inputs[0].default_value=weight
        link(a,n.inputs[1])
        link(b,n.inputs[2])
        return n.outputs[0]

    def relief(val,distance,strength):
        n=nodes.new('ShaderNodeBump')
        n.location=(390,-210)
        n.inputs['Distance'].default_value=distance
        n.inputs['Strength'].default_value=strength
        link(val,n.inputs['Height'])
        link(n.outputs['Normal'],bsdf.inputs['Normal'])

    color=paint.outputs['Color']
    bsdf.inputs['Roughness'].default_value=.82
    if name=='Patinated planter steel':
        # Broad oxidised plates carry vertical runoff marks above granular rust.
        patch=noise(3.6,4,None,(-760,230))
        rain=noise(3.7,3,(7.4,7.4,.80),(-720,-70))
        rust=mix(patch,rain,.33,'MIX',(-468,185))
        palette=colors(rust,((.23,'502D24'),(.77,'C58051'),(.38,'75402C'),
                             (.49,'945130'),(.58,'A75A3A'),(.665,'B67045')),(-172,170))
        color=mix(palette,color,.37,'SOFT_LIGHT',(165,180))
        pitting=noise(164,2,None,(-175,-295))
        relief(pitting,.004,.28)
        bsdf.inputs['Metallic'].default_value=.29
        bsdf.inputs['Roughness'].default_value=.73
    elif name=='Washed driveway aggregate':
        # F1 colours one irregular stone at a time. Distance to Edge describes
        # the recessed fines between them, independent of the camera distance.
        scale=70
        grain=nodes.new('ShaderNodeTexVoronoi')
        grain.location=(-760,225)
        grain.voronoi_dimensions='2D'
        grain.inputs['Scale'].default_value=scale
        link(vector,grain.inputs['Vector'])
        channel=nodes.new('ShaderNodeSeparateColor')
        channel.location=(-560,250)
        link(grain.outputs['Color'],channel.inputs[0])
        chips=colors(channel.outputs[0],((0,'393A39'),(1,'BAA58D'),(.31,'67686A'),
                                        (.59,'7D7977'),(.84,'898377'),(.95,'A39D92')),(-335,250))
        border=nodes.new('ShaderNodeTexVoronoi')
        border.location=(-760,-76)
        border.voronoi_dimensions='2D'
        border.feature='DISTANCE_TO_EDGE'
        border.inputs['Scale'].default_value=scale
        link(vector,border.inputs['Vector'])
        ridges=colors(border.outputs['Distance'],((.012,'85817B'),(.14,'FAF9F5')),(-322,-15))
        color=mix(chips,ridges,.80,'MULTIPLY',(0,170))
        relief(ridges,.0055,.54)
    elif name=='Clipped hedge interior':
        # Scattered leaves sit above the clipped volume. Deep irregular shadows
        # and tiny bumps between them carry their texture through miniature views.
        twigs=noise(24,3,None,(-650,200))
        shade=colors(twigs,((.27,'243720'),(.74,'82903D'),(.48,'4B602C')),(-425,200))
        color=mix(color,shade,.72,'MIX',(125,180))
        relief(twigs,.029,.70)
    elif name=='Diamond-sawn driveway slabs':
        mottling=noise(12,4,None,(-700,205))
        stone=colors(mottling,((.23,'827C76'),(.77,'C3B8AA'),(.50,'A79E98')),(-460,205))
        color=mix(color,stone,.69,'MIX',(120,180))
        grain = noise(210,2,None,(-275,-160))
        relief(grain,.0040,.31)
        bsdf.inputs['Roughness'].default_value=.77
    elif name=='Young tree bark':
        grain=noise(23,3,(2.2,2.2,.42),(-700,195))
        bark=colors(grain,((.28,'685C49'),(.72,'A3997D')),(-440,185))
        color=mix(color,bark,.34,'MIX',(120,150))
        relief(grain,.0018,.33)
    elif name in ('Fresh spring foliage','Pear petals and pollen'):
        bsdf.inputs['Roughness'].default_value=.62
        bsdf.inputs['Specular IOR Level'].default_value=.32
        # Light is visible through spring leaves and pale flower petals.
        thin=nodes.new('ShaderNodeBsdfTranslucent')
        thin.location=(620,-145)
        link(color,thin.inputs['Color'])
        balance=nodes.new('ShaderNodeMixShader')
        balance.location=(850,50)
        balance.inputs[0].default_value=.27 if name=='Pear petals and pollen' else .18
        link(bsdf.outputs[0],balance.inputs[1])
        link(thin.outputs[0],balance.inputs[2])
        nodes.get('Material Output').location=(1050,50)
        link(balance.outputs[0],nodes.get('Material Output').inputs['Surface'])
    link(color,bsdf.inputs['Base Color'])
    return mat


def finish_forecourt(obj):
    """Call directly after object_mesh, without adding to the common slot list."""
    materials = {
        'Weathering steel pear planters': (0,'Patinated planter steel'),
        'Broad driveway slabs': (STONE,'Diamond-sawn driveway slabs'),
        'Driveway border foliage': (FOLIAGE,'Fresh spring foliage'),
        'Rear fence border foliage': (FOLIAGE,'Fresh spring foliage'),
        'Side passage gravel': (STONE,'Washed driveway aggregate'),
        'Forecourt gravel': (STONE,'Washed driveway aggregate'),
        'Loose driveway chippings': (STONE,'Natural chipping faces'),
        'Clipped street hedge': (FOLIAGE,'Fresh spring foliage'),
        'Grasses beneath the pears': (FOLIAGE,'Fresh spring foliage'),
        'Front border grasses and lavender': (FOLIAGE,'Fresh spring foliage'),
    }
    tree = obj.name.startswith(('Flowering pear ', 'Dock hornbeam ', 'Garden hornbeam ',
                                'Fence tree ')) or obj.name == 'Street corner tree'
    entry = ((FOLIAGE,'Fresh spring foliage') if tree
             else materials.get(obj.name))
    if tree:
        obj.data.materials[2]=_surface('Young tree bark')
    if obj.name=='Clipped street hedge':
        obj.data.materials[5]=_surface('Clipped hedge interior')
    if obj.name.startswith('Flowering pear '):
        obj.data.materials[0]=_surface('Pear petals and pollen')
    if entry:
        slot,name=entry
        obj.data.materials[slot]=_surface(name)
