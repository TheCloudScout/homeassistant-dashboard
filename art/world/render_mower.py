"""Render the transparent Tuin stills with Blender's factory scene.

blender -b --factory-startup --python-exit-code 1 --python art/world/render_mower.py
"""

from math import copysign, cos, exp, pi, radians, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from viewpoints import install_viewpoints

OUTPUT = HERE.parents[1] / 'www/house/world/overlays/mower/back-yard'
# Lawn coordinates in metres and the heading of the nose, measured from +X.
POSES = (
    (3.86, 16.20, 121),
    (-1.55, 14.49, -96),
    (-6.10, 15.32, 32),
    (-7.02, 18.68, 177),
    (1.04, 17.72, 78),  # At the head of the dock steps.
)


def material(name, colour, roughness=.35, metal=0):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    inputs = mat.node_tree.nodes['Principled BSDF'].inputs
    inputs['Base Color'].default_value = (*colour, 1)
    inputs['Roughness'].default_value = roughness
    inputs['Metallic'].default_value = metal
    return mat


def housing(mat, rings, centre=0, power=.54, arches=False):
    """Loft rounded rectangles, with a raised shoulder over each drive wheel."""
    count = 96
    verts = []
    for length, width, height in rings:
        for i in range(count):
            angle = tau * i / count
            x = centre + length * copysign(abs(cos(angle)) ** power, cos(angle))
            y = width * copysign(abs(sin(angle)) ** power, sin(angle))
            z = height
            if arches:
                z += .067 * exp(-((x - .04) / .106) ** 2) * (y / .177) ** 4
            verts.append((x, y, z))
    faces = [tuple(reversed(range(count)))]
    for start in range(0, len(verts) - count, count):
        for i in range(count):
            a, b = start + i, start + (i + 1) % count
            faces.append((a, b, b + count, a + count))
    faces.append(tuple(range(len(verts) - count, len(verts))))
    mesh = bpy.data.meshes.new(mat.name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(mat.name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def wheel_part(mat, side, offset, radius, depth):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth,
                                       location=(.04, side * offset, .11), rotation=(pi / 2, 0, 0))
    obj = bpy.context.object
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new('Rim', 'BEVEL')
    bevel.width, bevel.segments = .003, 3


def sileno():
    tyre = material('Rubber', (.008, .009, .011), .56)
    graphite = material('Graphite bumper', (.057, .059, .065))
    silver = material('Silver shell', (.42, .44, .47), .32, .2)
    aqua = material('Turquoise trim', (.001, .58, .77), .28)
    lid = material('Control lid', (.035, .043, .055))
    orange = material('Stop button', (1, .10, .004))

    # Half length, half width, height. The narrow chassis leaves room for the tyres.
    housing(tyre, [(.232, .109, .032), (.253, .118, .046), (.255, .118, .157)])
    housing(graphite, [(.241, .123, .034), (.265, .137, .043), (.279, .143, .119),
                       (.276, .141, .146), (.257, .131, .159)], power=.44)
    for side in (-1, 1):
        wheel_part(tyre, side, .159, .11, .047)
        wheel_part(graphite, side, .182, .095, .006)
        wheel_part(aqua, side, .185, .091, .004)
        wheel_part(tyre, side, .187, .085, .004)
        for i in range(6):
            angle = tau * i / 6 + .24
            bpy.ops.mesh.primitive_cube_add(size=1, location=(
                .04 + .057 * cos(angle), side * .19, .11 + .057 * sin(angle)))
            spoke = bpy.context.object
            spoke.rotation_euler.y = -angle
            spoke.scale = (.063, .005, .016)
            spoke.data.materials.append(aqua)
        wheel_part(graphite, side, .189, .026, .009)

    # The bumper wraps across the centre of the wheels, below the arched cover.
    housing(graphite, [(.262, .181, .060), (.274, .196, .072), (.282, .196, .117),
                       (.28, .193, .131), (.271, .177, .141)])
    housing(tyre, [(.263, .168, .129), (.264, .172, .142), (.254, .168, .156)], arches=True)
    housing(silver, [(.258, .169, .146), (.260, .176, .152), (.254, .175, .166),
                     (.225, .152, .19), (.187, .111, .204), (.162, .080, .208)], arches=True)
    housing(aqua, [(.216, .10, .193), (.208, .098, .205), (.19, .079, .218),
                   (.182, .069, .22)], centre=-.014, power=.70)
    housing(lid, [(.173, .061, .219), (.171, .059, .223), (.162, .057, .226)],
            centre=-.009, power=.68)
    housing(tyre, [(.014, .022, .223), (.013, .021, .227)], centre=.133, power=1)
    housing(orange, [(.032, .062, .174), (.03, .061, .202), (.022, .054, .21)], centre=-.216)

    root = bpy.data.objects.new('Benny', None)
    bpy.context.collection.objects.link(root)
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            obj.parent = root
    # Keep the coloured trim legible at the panel's native resolution.
    root.scale = (1.25,) * 3
    return root


def studio(scene):
    scene.camera = install_viewpoints(scene)['back-yard']
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128
    scene.cycles.use_denoising = False
    scene.cycles.filter_width = 1.05
    scene.render.resolution_x, scene.render.resolution_y = 752, 640
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.compression = 100
    scene.render.dither_intensity = 0
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Sky')
    scene.world.color = (.19, .23, .29)
    for name, pos, colour, watts, size in (
        ('Sunlight', (-9, 6, 12), (1, .85, .68), 2600, 4),
        ('Sky fill', (10, 12, 9), (.65, .8, 1), 1150, 8),
        ('Canal rim', (-3, 23, 8), (1, .94, .84), 1200, 5),
    ):
        data = bpy.data.lights.new(name, 'AREA')
        data.energy, data.color, data.size = watts, colour, size
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lamp.location = pos
        lamp.rotation_euler = (Vector((-2, 16, 0)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=3)
    floor = bpy.context.object
    floor.is_shadow_catcher = True
    return floor


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mower = sileno()
    floor = studio(scene)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for number, (x, y, heading) in enumerate(POSES, 1):
        floor.location = mower.location = (x, y, 0)
        mower.rotation_euler.z = radians(heading)
        scene.render.filepath = str(OUTPUT / f'{number}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
