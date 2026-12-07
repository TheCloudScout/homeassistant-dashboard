"""Moulded two-wheel bins, based on the three collection-day reference cutouts."""

from math import cos, sin, pi
import geometry as g
from plot_layout import BIN_X, FIRST_BIN_Y, BIN_SPACING


def bins():
    for index, (label, lid, rim) in enumerate((
        ('Green', '4E763E', '688956'), ('Orange', 'CD762F', 'E68B46'),
        ('Blue', '376B94', '5383A8'),
    )):
        x, y = BIN_X, FIRST_BIN_Y + index * BIN_SPACING
        g.group('Kliko ' + label)

        def ring(width, depth, z, radius, dy=0):
            points = []
            for sx, sy, angle in ((1,1,0), (-1,1,90), (-1,-1,180), (1,-1,270)):
                for step in range(5):
                    a = (angle + step * 22.5) * pi / 180
                    points.append((x + sx*(width/2-radius) + radius*cos(a),
                                   y + dy + sy*(depth/2-radius) + radius*sin(a), z))
            return points

        def shell(sections, colours, cap):
            loops = [ring(*section) for section in sections]
            for lower, upper, colour in zip(loops, loops[1:], colours):
                for i in range(len(lower)):
                    j = (i+1) % len(lower)
                    g.quad(lower[i], lower[j], upper[j], upper[i], 0, colour)
            top = loops[-1]
            centre = (x, y + sections[-1][4], sections[-1][2])
            for i, point in enumerate(top):
                g.tri(point, top[(i+1) % len(top)], centre, 0, cap)

        shell([(.416,.405,.062,.047,-.019), (.447,.433,.105,.052,-.015),
               (.535,.516,.79,.055,0), (.566,.544,.824,.045,0),
               (.573,.549,.867,.036,0), (.55,.529,.884,.037,0)],
              ['252829','363838','2B2D2D','232627','434747'], '323535')
        shell([(.564,.543,.875,.041,0), (.577,.55,.889,.044,0),
               (.563,.54,.921,.048,0), (.535,.513,.933,.052,0)],
              ['262B2B', lid, rim], lid)
        # The lid pressing has two stepped shoulders, a raised centre and a front grip.
        shell([(.35,.34,.933,.051,.003), (.32,.315,.945,.047,.003)],
              [rim], lid)
        for side in (-1,1):
            xx = x+side*.208
            g.line([(xx,y-.16,.939),(xx,y+.075,.949),(xx-side*.027,y+.174,.939)],
                   .011,rim,n=9)
            g.beam((x+side*.252,y-.224,.918),(x+side*.252,y-.127,.927),.013,lid,n=10)
        g.beam((x-.092,y-.252,.918),(x+.092,y-.252,.918),.016,'303433',n=12)
        # Hinge, axle, rolling tyres and the radial pattern in each recessed hub.
        g.beam((x-.235,y+.266,.891),(x+.235,y+.266,.891),.018,'44484A',n=14)
        for side in (-1,1):
            xx=x+side*.192
            g.beam((xx-.042,y+.265,.89),(xx+.042,y+.265,.89),.029,lid,n=12)
            g.beam((x+side*.21,y+.163,.138),(x+side*.264,y+.163,.138),.122,'26282A',n=24)
            face=x+side*.267
            g.beam((face-side*.008,y+.163,.138),(face,y+.163,.138),.083,'424548',n=20)
            g.beam((face,y+.163,.138),(face+side*.009,y+.163,.138),.025,'666B6B',n=14)
            for k in range(8):
                a=k*pi/4
                g.beam((face,y+.163+.03*cos(a),.138+.03*sin(a)),
                       (face,y+.163+.067*cos(a),.138+.067*sin(a)),.009,'282B2C',n=6)
        for u in (-.185,-.11,.11,.185):
            g.quad((x+u-.014,y-.268,.821),(x+u+.014,y-.268,.821),
                   (x+u+.005,y-.255,.737),(x+u-.008,y-.255,.737),0,'292D2D')
        for side in (-1,1):
            g.line([(x+side*.180,y-.214,.13),(x+side*.218,y-.255,.777)],
                   .006,'414444',n=7)


def finish_bin(obj):
    """The lid and body are moulded plastic. The tyres retain a matte rubber surface."""
    import bpy
    plastic = bpy.data.materials.get('Moulded bin plastic')
    if plastic is None:
        plastic = obj.data.materials[0].copy()
        plastic.name = 'Moulded bin plastic'
        nodes = plastic.node_tree.nodes
        links = plastic.node_tree.links
        shader = nodes['Principled BSDF']
        shader.inputs['Roughness'].default_value = .38
        shader.inputs['Coat Weight'].default_value = .12
        shader.inputs['Coat Roughness'].default_value = .33
        grain = nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value = 700
        grain.inputs['Detail'].default_value = 2
        links.new(nodes.get('Texture Coordinate').outputs['UV'],grain.inputs['Vector'])
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .14
        bump.inputs['Distance'].default_value = .00019
        links.new(grain.outputs['Fac'],bump.inputs['Height'])
        links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    rubber_index = len(obj.data.materials)
    obj.data.materials.append(obj.data.materials[0])
    obj.data.materials[0] = plastic
    paint = obj.data.color_attributes['Paint'].data
    for face in obj.data.polygons:
        rgb = tuple(round(v*255) for v in paint[face.loop_start].color_srgb[:3])
        if rgb in ((38,40,42),(40,43,44)):
            face.material_index = rubber_index
    bevel = obj.modifiers.new('Moulded edge radius','BEVEL')
    bevel.width,bevel.segments = .004,3
    bevel.harden_normals = True
