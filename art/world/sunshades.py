"""Patio window zip screens and the retractable shade over the glazed Cube roof."""

import math

import bpy

# All public values mean percent open. The window screens rise to open. The
# awning rolls out towards the garden to open, above the fixed glass and louvres.
# Y increases towards the rear garden, to the viewer's right facing these windows
# from the side patio. IMG_1540 shows both screens and the masonry beside them.
PATIO_WINDOWS = {'Links': (6.60,7.45), 'Rechts': (7.97,8.82)}
PRESETS = {'Links': {'open': 100, 'part': 80, 'closed': 0},
           'Rechts': {'open': 100, 'part': 80, 'closed': 0},
           'Cube': {'closed': 0, 'part': 20, 'open': 100}}
BASELINE = ('open', 'open', 'closed')


def material(name, colour, rough=.65, metal=0, transmission=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*colour, 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if transmission:
        transparent = tree.nodes.new('ShaderNodeBsdfTransparent')
        mix = tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = transmission
        tree.links.new(bsdf.outputs[0], mix.inputs[1])
        tree.links.new(transparent.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes['Material Output'].inputs['Surface'])
    return mat


class Parts:
    """Small pieces sharing an object and origin so their transforms stay together."""
    def __init__(self):
        self.verts, self.faces, self.materials, self.indices = [], [], [], []

    def face(self, indices, mat):
        if mat not in self.materials:
            self.materials.append(mat)
        self.faces.append(indices)
        self.indices.append(self.materials.index(mat))

    def box(self, x0, y0, z0, x1, y1, z1, mat):
        n = len(self.verts)
        self.verts.extend([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
                           (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)])
        for corners in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.face([n+i for i in corners], mat)

    def object(self, col, name, origin=(0, 0, 0), bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for mat in self.materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', self.indices)
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        obj.location = origin
        if bevel:
            edge = obj.modifiers.new('Rounded extrusion edges', 'BEVEL')
            edge.width, edge.segments = bevel, 2
        return obj


def drive(obj, path, axis, source, control, expression):
    driver = obj.driver_add(path, axis).driver
    var = driver.variables.new()
    var.name = 'value'
    var.type = 'SINGLE_PROP'
    var.targets[0].id = source
    var.targets[0].data_path = f'["{control} open (%)"]'
    driver.expression = expression


def add_shades(scene=None):
    scene = scene or bpy.context.scene
    rig = bpy.data.objects['House settings']
    col = bpy.data.collections.get('Garden sunshades')
    if col is not None:
        return rig
    col = bpy.data.collections.new('Garden sunshades')
    bpy.data.collections['Property'].children.link(col)
    # Anthracite grey (sRGB 56,62,66) converted to Blender's linear RGB.
    charcoal = material('Sunshade anthracite extrusions', (.0395,.0482,.0545), .43, .28)
    fabric = material('Anthracite woven screen', (.0395,.0482,.0545), .88, transmission=.035)
    seam = material('Anthracite sun canvas folded seam', (.035,.042,.048), .90)
    for key,state in zip(PRESETS, BASELINE):
        prop = f'{key} open (%)'
        rig[prop] = float(PRESETS[key][state])
        desc = '100 extends the Cube awning fully over the roof.' if key == 'Cube' else '100 retracts the window screen into its headbox.'
        rig.id_properties_ui(prop).update(min=0.0,max=100.0,description=desc)

    rig.update_tag()
    bpy.context.view_layer.update()
    for key,(y0,y1) in PATIO_WINDOWS.items():
        # The zip guides and headbox sit outside the brick reveals, as in IMG_1540.
        fixed = Parts()
        x,top,bottom = 3.207,2.295,.178
        fixed.box(x-.046,y0-.045,top-.008,x+.072,y1+.045,top+.112,charcoal)
        for y in (y0-.006,y1-.020):
            fixed.box(x-.030,y,bottom,x+.025,y+.026,top,charcoal)
        fixed.object(col, key+' roller cassette and guides', bevel=.003)
        p = Parts()
        p.box(-.002,y0+.012,bottom-top,.002,y1-.012,0,fabric)
        screen = p.object(col, key+' exterior screen', (x,0,top))
        drive(screen,'scale',2,rig,key,'1-value/100')
        p = Parts()
        p.box(-.012,y0+.006,-.010,.012,y1-.006,.014,charcoal)
        bar = p.object(col, key+' screen hem', (x,0,top), .002)
        drive(bar,'location',2,rig,key,f'{top}-({top}-{bottom})*(1-value/100)')

    fixed = Parts()
    fixed.box(-3.083,10.10,2.59,3.083,10.224,2.694,charcoal)
    for x in (-3.052,3.026):
        fixed.box(x,10.18,2.602,x+.026,12.055,2.631,charcoal)
    fixed.object(col, 'Cube roof cassette and guide tracks', bevel=.006)
    p = Parts()
    # Fabric surface follows the shallow roof pitch, with a little tension sag.
    for j in range(7):
        x=-3.025+6.05*j/6
        sag=.010*math.sin(math.pi*j/6)
        p.verts.extend([(x,0,-sag),(x,1.835,-.022-sag)])
        if j:
            i=j*2
            p.face((i-2,i,i+1,i-1),fabric)
    # The broad canopy is made of three sewn widths. A small overlapping hem
    # catches the grazing roof light and moves with the rest of the fabric.
    for j in (2,4):
        x=-3.025+6.05*j/6
        z=.0015-.010*math.sin(math.pi*j/6)
        i=len(p.verts)
        p.verts.extend([(x,0,z),(x+.012,0,z),(x+.012,1.835,z-.022),(x,1.835,z-.022)])
        p.face((i,i+1,i+2,i+3),seam)
    cloth = p.object(col,'Cube retractable roof fabric',(0,10.195,2.660))
    for axis in (1,2):
        drive(cloth,'scale',axis,rig,'Cube','value/100')
    p = Parts()
    p.box(-3.033,-.022,-.018,3.033,.022,.013,charcoal)
    bar = p.object(col,'Cube roof leading rail',(0,10.195,2.660),.003)
    drive(bar,'location',1,rig,'Cube','10.195+1.835*value/100')
    drive(bar,'location',2,rig,'Cube','2.660-.022*value/100')
    bpy.context.view_layer.update()
    return rig


def set_shades(rig, links, rechts, cube):
    for key,value in zip(PRESETS,(links,rechts,cube)):
        rig[f'{key} open (%)'] = float(PRESETS[key][value])
    rig.update_tag()
