"""Rig the snow that interacts with the dashboard's stationary states."""

import bpy
import numpy as np


def drive(owner, name, rig, control, expression, index=None):
    fcurve = owner.driver_add(name) if index is None else owner.driver_add(name, index)
    driver = fcurve.driver
    var = driver.variables.new()
    var.name = 'value'
    var.targets[0].id = rig
    var.targets[0].data_path = f'["{control}"]'
    driver.expression = expression


def prepare(scene):
    rig = scene.objects['House settings']
    blanket = scene.objects['Settled snow on the grounds and architecture']
    # The roof and the ground share one continuous precipitation mesh. Only the
    # garage portion should disappear when the interior plate is photographed.
    group = blanket.vertex_groups.new(name='Garage roof snow')
    vertices = np.empty((len(blanket.data.vertices), 3), dtype='f')
    blanket.data.vertices.foreach_get('co', vertices.ravel())
    x, y, z = vertices.T
    garage = (x > -7.76) & (x < -3.09) & (y > 2.03) & (y < 10.15) & (z > 2.89) & (z < 3.65)
    indices = np.flatnonzero(garage)
    if len(indices) < 1000:
        raise ValueError('Missing snow over the garage roof')
    group.add(indices.tolist(), 1, 'REPLACE')
    mask = blanket.modifiers.new('Open the roof with its snow', 'MASK')
    mask.vertex_group = group.name
    mask.invert_vertex_group = True
    blanket.modifiers.move(len(blanket.modifiers)-1, 0)
    for prop in ('show_render', 'show_viewport'):
        drive(mask, prop, rig, 'Garage roof cutaway', 'value')

    for pickup, colour in enumerate(('Green', 'Orange', 'Blue'), 1):
        cap = scene.objects['Snow on Kliko '+colour]
        # Disturb the loose accumulation at the front/handle side of the lid
        # when the bin is wheeled out. The undisturbed rear edge retains its cap.
        cap.shape_key_add(name='Stored snow')
        swept = cap.shape_key_add(name='Brushed pickup lid')
        points = np.empty((len(swept.data), 3), dtype='f')
        swept.data.foreach_get('co', points.ravel())
        x, y, z = points.T
        cx = (x.min()+x.max())*.5
        cy = (y.min()+y.max())*.5
        line = cy+.045+.20*(x-cx)+.027*np.sin((x-cx)*27)+.013*np.sin((x-cx)*57)
        swept_amount = np.clip((line-y)/.082, 0, 1)
        z -= .125*swept_amount
        swept.data.foreach_set('co', points.ravel())
        drive(swept, 'value', rig, 'Kerb bin', f'value == {pickup}')

    # The tyre-side end stays mated. Gently lift the section that would otherwise
    # sit below the winter surface, sampling the actual snow at each control point.
    surface = blanket.evaluated_get(bpy.context.evaluated_depsgraph_get())
    cable = scene.objects['Deployed charging cable']
    for point in cable.data.splines[0].bezier_points[1:-1]:
        x, y, z = point.co
        if z < .25:
            hit, top, _, _ = surface.ray_cast((x,y,.6), (0,0,-1))
            if hit:
                point.co.z = max(z, top.z+cable.data.bevel_depth*.83)

    for i in range(1,4):
        receivers = scene.objects[f'Pear blossom bounce {i}'].light_linking.receiver_collection
        rime = scene.objects[f'Rime on Flowering pear {i}']
        if rime.name not in receivers.objects:
            receivers.objects.link(rime)

    # Above the glazed roof, the extending awning clears the settled powder.
    cloth = scene.objects['Cube retractable roof fabric']
    drive(cloth, 'location', rig, 'Cube open (%)', '2.660 + .075*min(value/8,1)', 2)
    bar = scene.objects['Cube roof leading rail']
    existing = bar.animation_data.drivers.find('location', index=2)
    existing.driver.expression = '2.660-.022*value/100+.075*min(value/8,1)'
    rig.update_tag()
    scene.frame_set(scene.frame_start)
