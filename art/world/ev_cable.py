"""Model the deployed wall-connector lead and its plug in the Highland's rear-left port."""

import math

import bmesh
import bpy
from mathutils import Vector

from performance import finish

CONTROL = 'Car plugged in'
# The lead drops from the underside of the wall box, rests on the paver behind
# the bumper, then turns around the left rear quarter and rises to the plug.
LEAD = [(-7.31,2.015,.87), (-7.31,1.98,.70), (-7.20,1.82,.31),
        (-6.94,1.65,.098), (-6.64,1.57,.059), (-6.11,1.56,.059),
        (-5.59,1.64,.059), (-5.16,1.62,.061), (-4.88,1.44,.102),
        (-4.78,1.20,.266), (-4.81,.94,.523), (-4.86,.825,.655)]
PORT = Vector((.785, 1.96, .855))
# Axial sections of the connector, relative to the port in car-local metres.
GRIP = [(0,.039), (.024,.042), (.034,.052), (.095,.055),
        (.135,.049), (.181,.039), (.227,.031), (.255,.026), (.285,.021)]


def add_charging_lead(rig, car, collection):
    rig[CONTROL] = False
    rubber = finish('Wall connector cable jacket', (.026,.031,.034), .08,.36)
    shell = finish('Wall connector graphite grip', (.078,.085,.092), .15,.29)
    trim = finish('Connector collar', (.22,.23,.23), .44,.29)
    lens = finish('Open charge port flap', (.043,.012,.014), .27,.22)
    objects = []

    def mesh(name, verts, faces, material, smooth=False):
        data = bpy.data.meshes.new(name)
        data.from_pydata(verts, [], faces)
        data.materials.append(material)
        for face in data.polygons:
            face.use_smooth = smooth
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        objects.append(obj)
        return obj

    # Reuse the exact charger housing, removing its stored cable in this state.
    stored = bpy.data.objects['charger']
    housing = stored.data.copy()
    body = bmesh.new()
    body.from_mesh(housing)
    loop = [p for p in body.verts if p.co.y < 2.015]
    bmesh.ops.delete(body, geom=loop, context='VERTS')
    assert len(body.faces) == 12, 'Expected only the twelve housing triangles'
    body.to_mesh(housing)
    body.free()
    housing.name = 'Wall connector housing'
    in_use = bpy.data.objects.new('Wall connector in use', housing)
    collection.objects.link(in_use)
    objects.append(in_use)

    bpy.context.view_layer.update()
    port = car.matrix_world @ PORT
    outward = Vector((.982,.10,.160)).normalized()

    def turned(name, centre, direction, profile, surface, flatten=1):
        across = direction.cross(Vector((0,0,1))).normalized()
        up = across.cross(direction).normalized()
        verts, faces = [], []
        sides = 24
        for distance,radius in profile:
            ring = centre + distance*direction
            for j in range(sides):
                angle = 2*math.pi*j/sides
                verts.append(ring + across*(math.cos(angle)*radius)
                             + up*(math.sin(angle)*radius*flatten))
            if len(verts)>sides:
                start = len(verts)-2*sides
                for j in range(sides):
                    a,b = start+j,start+(j+1)%sides
                    faces.append((a,a+sides,b+sides,b))
        faces.extend([tuple(reversed(range(sides))),tuple(range(len(verts)-sides,len(verts)))])
        return mesh(name,verts,faces,surface,True)

    turned('Charge port gasket', port-outward*.006, outward, [(0,.077),(.02,.074)],rubber,.84)
    turned('Type 2 connector',port,outward,GRIP[:4],shell,.93)
    turned('Connector grip collar',port,outward,[(.085,.055),(.091,.057),(.099,.054)],trim,.94)
    # The handle bends downwards so the strain relief follows the suspended lead.
    bend = Vector((.65,.05,-.76)).normalized()
    handle_origin = port+outward*.095
    handle = [(d-.095, r) for d,r in GRIP[3:]]
    turned('Angled charging handle',handle_origin,bend,handle,shell,.94)
    tail = handle_origin + bend*handle[-1][0]
    turned('Cable strain relief',tail,bend,[(0,.025),(.023,.026),(.038,.019),(.066,.017)],rubber)
    roof = port + Vector((-.007,0,.074))
    verts = [roof+Vector(v) for v in [(0,-.076,0),(.025,.073,.011),(.112,.074,.063),
             (.143,-.06,.082),(.135,-.089,.066)]]
    flap = mesh('Lifted charge port door',verts,[tuple(range(5))],lens)
    mod = flap.modifiers.new('Flap thickness','SOLIDIFY')
    mod.thickness = .008

    data = bpy.data.curves.new('Tethered lead', 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 16
    data.bevel_depth = .016
    data.bevel_resolution = 4
    data.use_fill_caps = True
    data.materials.append(rubber)
    spline = data.splines.new('BEZIER')
    points = [Vector(p) for p in LEAD] + [tail+bend*.066]
    spline.bezier_points.add(len(points)-1)
    for pt,xyz in zip(spline.bezier_points, points):
        pt.co = xyz
        pt.handle_left_type = pt.handle_right_type = 'AUTO'
    # At both connectors the jacket departs along the connector axis.
    for i,axis in [(0,Vector((0,-.12,-1)).normalized()),(-1,-bend)]:
        pt = spline.bezier_points[i]
        pt.handle_left_type = pt.handle_right_type = 'FREE'
        pt.handle_left,pt.handle_right = pt.co-axis*.025,pt.co+axis*.025
    lead = bpy.data.objects.new('Deployed charging cable',data)
    collection.objects.link(lead)
    objects.append(lead)
    for obj in [stored,*objects]:
        for prop in ('hide_render','hide_viewport'):
            driver = obj.driver_add(prop).driver
            for key,control in [('plugged',CONTROL),('home','Tesla at home')]:
                var = driver.variables.new()
                var.name = key
                var.targets[0].id = rig
                var.targets[0].data_path = f'["{control}"]'
            driver.expression = 'plugged and home' if obj==stored else 'not (plugged and home)'
