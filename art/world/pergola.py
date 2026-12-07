"""The glazed kamado, split logs, reed screen and festoon bulbs in the pergola artwork."""

import math
import random

import geometry as g
import firewood
import wisteria
from forecourt import _surface


def turned(x, y, profile, colour, material=0, sides=48):
    """Turn a radius/height profile around its vertical axis."""
    prev = None
    for radius,z in profile:
        ring = [(x+radius*math.cos(i*math.tau/sides), y+radius*math.sin(i*math.tau/sides), z)
                for i in range(sides)]
        if prev:
            for i in range(sides):
                j = (i+1) % sides
                g.quad(prev[i],prev[j],ring[j],ring[i],material,colour)
        prev = ring


def kamado():
    x,y = 3.94,1.52
    dark = '282726'
    g.group('Kamado ceramic')
    turned(x,y,[(.17,.365),(.219,.393),(.27,.49),(.326,.67),(.354,.84),
                (.355,.91),(.352,.94)],'942926',12)
    turned(x,y,[(.355,.955),(.367,.978),(.365,1.007),(.341,1.073),(.292,1.145),
                (.213,1.211),(.121,1.244),(.08,1.248)],'AD2527',12)
    g.group('Kamado stand and fittings')
    turned(x,y,[(.355,.910),(.362,.917),(.362,.941),(.356,.948),(.366,.959),
                (.369,.981),(.355,.986)],dark)
    turned(x,y,[(.080,1.243),(.080,1.267),(.065,1.270),(.064,1.311),(.080,1.314),
                (.079,1.331),(.002,1.338)],dark)
    for sign in (-1,1):
        for side in (-1,1):
            a,b=(x+sign*.23,y+side*.22,.158),(x+sign*.14,y+side*.14,.52)
            g.beam(a,b,.021,dark,n=10)
            g.beam((a[0]-.020,a[1],.131),(a[0]+.020,a[1],.131),.054,'242422',n=16)
        g.beam((x+sign*.23,y-.21,.31),(x+sign*.23,y+.21,.31),.017,dark,n=8)
        for j in range(5):
            xx=x+sign*(.329+j*.047)
            g.box(xx-.021,y-.185,.892,xx+.021,y+.185,.918,'594339',0)
        for dy in (-.15,.15):
            g.beam((x+sign*.32,y+dy,.75),(x+sign*.52,y+dy,.883),.012,dark,n=8)
        g.beam((x+sign*.115,y+.336,.93),(x+sign*.115,y+.40,.91),.012,dark,n=8)
    g.beam((x-.151,y+.404,.911),(x+.151,y+.404,.911),.024,'7C6249',2,16)
    g.box(x-.103,y+.286,.52,x+.103,y+.305,.62,'5A5349')
    g.box(x-.081,y+.304,.54,x+.031,y+.311,.589,'201E1D')
    # Small enamel thermometer set into the curved lid.
    g.beam((x,y+.274,1.113),(x,y+.292,1.126),.034,'A6A098',n=24)
    g.beam((x,y+.292,1.126),(x,y+.297,1.130),.027,'E8DFC6',n=24)
    g.beam((x-.011,y+.299,1.121),(x+.011,y+.298,1.141),.0028,'453B37',n=5)


def reed_screen():
    rng = random.Random(393)
    g.group('Woven reed screen')
    for i in range(134):
        x = 3.223+i*.0198
        y = .811+rng.uniform(-.004,.014)
        g.beam((x,y,.08),(x+rng.uniform(-.014,.014),y,1.96+rng.uniform(-.05,.05)),
               rng.uniform(.008,.011),rng.choice(('75583F','66503A','826B4F','594B3B')),n=5)
    for z in (.29,.81,1.37,1.78):
        g.beam((3.22,.828,z),(5.86,.828,z),.0035,'544C41',n=4)


def pergola_details():
    archived_rack = {g.rgb(c) for c in ('685446', '544E46', '5B544B',
                                       'C48F57', 'CEA16D', 'D4AE75', 'AC7C4D')}

    def keep(r):
        x,y,z = (r[i:9:3] for i in range(3))
        # The new full-length patio fence replaces these fourteen blockout boards.
        if r[12]==2 and all(xx in (5.88,5.99) for xx in x) and all(yy in (.52,9.76) for yy in y):
            return False
        if r[12]==9:
            return False
        if min(z)>.076 and max(z)<1.37 and min(x)>3.34 and max(x)<4.47 and min(y)>.97 and max(y)<1.82:
            return False
        # Match the infill, old billets and steelwork by paint as well as position.
        # The top of a paving slab shares the footprint of the bottom shelf.
        return not (r[9:12] in archived_rack and min(x)>5 and max(x)<5.82
                    and min(y)>.98 and max(y)<1.57)
    g.groups['side pergola'] = [r for r in g.groups['side pergola'] if keep(r)]
    kamado()
    reed_screen()
    firewood.stack_firewood()
    wisteria.add_wisteria()
    for x,y,lower,_ in g.lamps[5:-3]:
        g.group('Clear festoon bulbs')
        turned(x,y,[(.001,lower+.003),(.026,lower+.012),(.036,lower+.037),(.037,lower+.057),
                    (.028,lower+.080),(.018,lower+.099),(.018,lower+.116)],'E1D6AE',17,24)
        g.group('Festoon filaments')
        for offset in (-.008,.008):
            g.beam((x+offset,y,lower+.035),(x-offset*.50,y,lower+.084),
                   .0026,'FFD187',9,6)


def finish_pergola(obj):
    if obj.name.startswith(firewood.PREFIX):
        firewood.finish_log(obj)
        return
    if obj.name in (wisteria.WOOD, wisteria.LEAVES, wisteria.FLOWERS):
        obj.data.materials[2] = _surface('Young tree bark')
        obj.data.materials[4] = _surface('Fresh spring foliage')
        obj.data.materials[0] = _surface('Pear petals and pollen')
        for face in obj.data.polygons:
            face.use_smooth = face.material_index in (0, 4)
        return
    if obj.name not in ('Kamado ceramic','Clear festoon bulbs'):
        return
    for p in obj.data.polygons:
        p.use_smooth = True
    if obj.name=='Kamado ceramic':
        mat = obj.data.materials[12].copy()
        mat.name = 'Glazed garnet kamado ceramic'
        obj.data.materials[12] = mat
        tree = mat.node_tree
        bsdf = tree.nodes['Principled BSDF']
        bsdf.inputs['Metallic'].default_value = .04
        bsdf.inputs['Coat Weight'].default_value = .86
        bsdf.inputs['Coat Roughness'].default_value = .15
        grain = tree.nodes.new('ShaderNodeTexVoronoi')
        grain.inputs['Scale'].default_value = 155
        tree.links.new(tree.nodes['Texture Coordinate'].outputs['Object'],grain.inputs['Vector'])
        bump = tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .34
        bump.inputs['Distance'].default_value = .0019
        tree.links.new(grain.outputs['Distance'],bump.inputs['Height'])
        tree.links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
