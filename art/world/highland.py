"""Place the credited Highland mesh nose-first on the driveway, in metres."""

from pathlib import Path
import math

import bpy
from mathutils import Matrix, Vector

from performance import performance_trim


SOURCE = Path(__file__).parent / 'vehicles/highland.glb'
CREDIT = ('2024 Tesla Model 3 by RBLXSupercars, shared by brandonleong28. '
          'https://sketchfab.com/3d-models/2024-tesla-model-3-fd22be415215453693d67e33aa7812d0 '
          'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. '
          'Adapted paint, glazing, wheels, brakes, lighting and aero trim.')


def finish_materials():
    # The OBJ export grouped faces by finish. Preserve the UV-mapped interior and tyres.
    def surface(name):
        return bpy.data.materials[name].node_tree.nodes.get('Principled BSDF').inputs

    paint = surface('Geohoodsub00021Mtl')
    paint['Base Color'].default_value = (.315,.0055,.012,1)
    paint['Metallic'].default_value = .47
    paint['Roughness'].default_value = .255
    paint['Coat Weight'].default_value = 1
    paint['Coat Roughness'].default_value = .095
    for name in ('Geodoorl2sub31Mtl','Geodoorr2sub31Mtl','Geoextwindow0021Mtl'):
        glazing = surface(name)
        glazing['Base Color'].default_value = (.024,.035,.045,1)
        glazing['Roughness'].default_value = .10
        glazing['Metallic'].default_value = .27
        glazing['Alpha'].default_value = .87
        glazing['Coat Weight'].default_value = 1
        glazing['Coat Roughness'].default_value = .06
    chrome = surface('Geohoodsub00031Mtl')
    chrome['Base Color'].default_value = (.48,.50,.52,1)
    chrome['Roughness'].default_value = .23
    rim = surface('Georimblurlfsub021Mtl')
    rim['Base Color'].default_value = (.095,.103,.111,1)
    rim['Metallic'].default_value = .82
    rim['Roughness'].default_value = .27
    tyre = surface('Tire1Mtl')
    tyre['Roughness'].default_value = .70


def parked_car(collection):
    initial = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    imported = set(bpy.data.objects) - initial
    panels = sorted((obj for obj in imported if obj.type == 'MESH'), key=lambda obj: obj.name)
    bounds = [obj.matrix_world @ Vector(p) for obj in panels for p in obj.bound_box]
    lo = Vector([min(v[i] for v in bounds) for i in range(3)])
    hi = Vector([max(v[i] for v in bounds) for i in range(3)])
    centre = Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    to_metres = Matrix.Scale(4.72 / (hi.x-lo.x), 4)
    align = Matrix.Rotation(-math.pi/2,4,'Z') @ to_metres @ Matrix.Translation(-centre)
    for obj in panels:
        obj.data.transform(align @ obj.matrix_world)
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
    panels.append(performance_trim(panels))
    finish_materials()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in panels:
        obj.select_set(True)
    car = panels[0]
    bpy.context.view_layer.objects.active = car
    bpy.ops.object.join()
    car.name = 'Tesla'
    car.data.name = '2024 Model 3 Highland'
    car.location = (-5.95,-1.20,.040)
    car['Model credit'] = CREDIT
    if collection not in car.users_collection:
        collection.objects.link(car)
    for source in list(car.users_collection):
        if source != collection:
            source.objects.unlink(car)
    for obj in list(bpy.data.objects):
        if obj not in initial and obj.type == 'EMPTY':
            bpy.data.objects.remove(obj,do_unlink=True)
    return car
