"""Build the editable Blender house from the archived, metre-scale exterior study."""

import argparse
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'sources/early-blockout'))
import geometry as g
from cameras import make_cameras
from foliage import DOCK_TREES, FENCE_TREES, GARDEN_TREES, replace_canopies
from driveway_studio import driveway_lights, floor
from highland import parked_car
from ev_cable import add_charging_lead
from front_elevation import front_materials, front_lighting, make_front_elevation
from forecourt import make_forecourt, finish_forecourt
from garden_borders import make_garden_borders
from garage_energy import equipment, equipment_labels, roof_controls
from wheelie_bins import bins, finish_bin
from garden_fences import garden_fences, finish_fence
from plot_layout import GATE_POST_X, BIN_X, FIRST_BIN_Y, BIN_SPACING, KERB_X, KERB_Y
from waterfront import board_uvs, make_waterfront, BANK, DECK, EDGE, LEFT, RIGHT
from exterior import garden_detail, roof_tiles, veranda
from pergola import finish_pergola, pergola_details
from seating import furnished_terraces
from rear_rooms import build_rear_rooms, window_lighting
from materials import GARDEN_SURFACES, SURFACES, material
from terrace import cube_front, garden_paving
from sunshades import add_shades


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def object_mesh(name, rows, mats, col):
    # One indexed mesh per editable assembly. Keep facet colours and metre-scale UVs.
    records = np.asarray(rows)
    triangles = records[:, :9].reshape(-1, 3, 3).astype('f')
    points, indices = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], indices.reshape(-1, 3).tolist())
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index', records[:, 12].astype('i'))
    paint = mesh.color_attributes.new('Paint', 'BYTE_COLOR', 'CORNER')
    rgba = np.column_stack([records[:, 9:12], np.ones(len(records))])
    paint.data.foreach_set('color_srgb', np.repeat(rgba.astype('f'), 3, axis=0).ravel())
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    axis = np.argmax(np.abs(normals), axis=1)
    x, y, z = triangles.transpose(2, 0, 1)
    u = np.where(axis[:, None] == 0, y, x)
    v = np.where(axis[:, None] == 2, y, z)
    roof = records[:, 12] == 3
    u[roof], v[roof] = y[roof], z[roof] * 1.31
    # Grain follows each plank along its longest projected dimension.
    crosswise = np.isin(records[:, 12], (2,16)) & (np.ptp(u,axis=1) > np.ptp(v,axis=1))
    u[crosswise], v[crosswise] = v[crosswise].copy(), u[crosswise].copy()
    if name in ('Continuous timber landing','Timber retaining boards','Timber retaining caps'):
        board_uvs(triangles,u,v)
    if np.any(records[:, 12] == 7):
        pane_uv = mesh.uv_layers.new(name='Pane')
        uv_values = np.stack([u,v],axis=-1)
        norm = (uv_values-uv_values.min(axis=1,keepdims=True))/np.maximum(np.ptp(uv_values,axis=1,keepdims=True), .001)
        pane_uv.uv.foreach_set('vector', norm.astype('f').ravel())
    uv = mesh.uv_layers.new(name='Metres')
    uv.active_render = True
    uv.uv.foreach_set('vector', np.stack([u, v], axis=-1).astype('f').ravel())
    mesh.update()
    return obj


def street_flag():
    # The wall bracket sits above the French balcony, just outside the right jamb.
    g.group('Dutch flag')
    wall = (2.38,-.045,4.02)
    tip = (2.16,-1.47,5.78)
    g.box(2.31,-.06,3.98,2.45,.005,4.18,'D6D4CA')
    g.beam(wall,tip,.023,'DDDCD2',n=10)
    g.beam(tip,(2.154,-1.505,5.817),.035,'E1DCCD',n=10)

    def cloth(hoist, width):
        # The hoist follows the upper pole. The free edge drops under its own weight.
        fold = math.sin(hoist*7.4+width*2.7)
        x = 2.165 + .135*hoist + width*(.10+.16*fold)
        y = -1.435 + .82*hoist - width*(.24+.19*math.sin(hoist*4.2))
        z = 5.735 - 1.015*hoist - width*(1.07+.12*math.sin(math.pi*hoist))
        return x,y,z

    for stripe, colour in enumerate(('AE2737','F0EFE8','254687')):
        for row in range(5):
            top = (stripe*5+row)/15
            bottom = (stripe*5+row+1)/15
            for column in range(9):
                left,right = column/9,(column+1)/9
                g.quad(cloth(top,left),cloth(top,right),cloth(bottom,right),cloth(bottom,left),0,colour)


def add_plot():
    # Retain just this plot from the neighbourhood study and cap its exposed edges.
    replace_canopies()
    del g.groups['neighbours'], g.groups['Tesla']
    for name in ('ground and hardscape', 'planting'):
        g.groups[name] = [row for row in g.groups[name]
                          if min(row[:9:3]) >= -8.98 and max(row[:9:3]) <= 6.35
                          and min(row[1:9:3]) >= -5.1 and max(row[1:9:3]) <= 23.6]
    # The archived study has a segmented kerb under the old garage-side fence.
    # Carry it out to the new boundary with the fence posts and their trees.
    shifted = []
    for row in g.groups['ground and hardscape']:
        if row[9:12] == g.rgb('A59C87') and max(row[:9:3]) < -8.5:
            row = tuple(v+LEFT+8.88 if i in (0,3,6) else v for i,v in enumerate(row))
        shifted.append(row)
    g.groups['ground and hardscape'] = shifted
    g.group('Diorama foundation')
    g.box(LEFT, -4.94, -.35, RIGHT, 12.54, -.10, '48423C', 6)
    g.box(LEFT, -4.94, -.105, RIGHT, 12.54, -.045, '657145', 5)
    for x in (LEFT, RIGHT-.08):
        g.box(x, -4.94, -.13, x+.08, BANK, .005, '6D695C', 6)
    g.box(LEFT, -4.94, -.13, RIGHT, -4.83, .01, '7E7A6F', 6)
    make_waterfront()
    g.group('Pear blossom')
    for x in g.pear_positions:
        for _ in range(120):
            a = g.rng.uniform(0, 2*math.pi)
            t = g.rng.uniform(-1, 1)
            r = math.sqrt(1-t*t) * g.rng.uniform(.54, .75)
            g.oval(x+r*math.cos(a), -3.02+r*math.sin(a), 2.35+t*.8,
                   .038,.04,.033, g.rng.choice(['E8D9BE','CCC4AB','F2E4D7']), 4, 5, 3)
    # The Cube's overhead glass catches the sky above the rear rooms.
    g.groups['veranda'] = [(*r[:12],13) if r[12]==7 and min(r[2:9:3])>2.63 else r
                           for r in g.groups['veranda']]
    g.group('Canal planting')
    for side in (-1,1):
        for i in range(18):
            x = side*(2.9+i*.13)
            y = 19.80+g.rng.uniform(-.14,.14)
            for _ in range(11):
                xx,yy = x+g.rng.uniform(-.12,.12),y+g.rng.uniform(-.1,.1)
                h = g.rng.uniform(.21,.49)
                g.tri((xx-.019,yy,.018),(xx+.019,yy,.018),(xx+.06,yy+.03,h),4,'7C8D5D')
                g.oval(xx+.06,yy+.03,h,.017,.018,.073,g.rng.choice(['A589A8','967E98']),4,5,3)
    # Narrow alloy lips catch a highlight between adjacent dark modules at display size.
    g.group('Solar frame lips')
    for roof in ('driveway roof PV','opposite roof PV','garage closed'):
        frames = [r for r in g.groups[roof] if r[12]==0 and r[9:12]==g.rgb('91A3AE')]
        for first,second in zip(frames[::2], frames[1::2]):
            corners = (first[:3], first[3:6], first[6:9], second[6:9])
            edge = [(x,y,z+.014) for x,y,z in corners]
            g.line(edge+[edge[0]],.012,'8796A0',0,5)
    street_flag()
    bins()
    # Rebuild the outer garage wall in three permanent pieces around a removable panel.
    gx, gy = g.gx, g.gy
    for name, x_range in [('garage permanent', (gx, gx+.14)), ('garage closed', (gx-.025, gx+.015))]:
        g.groups[name] = [r for r in g.groups[name] if not (
            all(any(abs(x-bound)<.00001 for bound in x_range) for x in r[:9:3])
            and min(r[1:9:3]) >= gy and max(r[1:9:3]) <= 10)]
    g.group('garage permanent')
    for y1,y2,z1,z2 in [(gy,gy+.40,.10,2.90),(gy+4.30,10,.10,2.90),
                          (gy+.40,gy+4.30,.10,.32),(gy+.40,gy+4.30,2.55,2.90)]:
        g.box(gx-.025,y1,z1,gx+.14,y2,z2,'AB694F',1)
    g.group('Garage wall panel')
    g.box(gx-.025,gy+.40,.32,gx+.14,gy+4.30,2.55,'AB694F',1)
    # Move the equipment onto the opposite interior wall facing the opening.
    reflected = []
    for row in g.groups['cutaway interior']:
        if max(row[:9:3]) <= gx+.76 and min(row[1:9:3]) > gy+.23:
            row = list(row)
            for i in (0,3,6):
                row[i] = -10.77-row[i]
        reflected.append(row)
    g.groups['cutaway interior'] = reflected
    roof_tiles()
    veranda()
    garden_detail()
    furnished_terraces()
    garden_paving()
    cube_front()
    pergola_details()


def prop_driver(owner, path, rig, prop, expression, index=None):
    fcurve = owner.driver_add(path) if index is None else owner.driver_add(path, index)
    driver = fcurve.driver
    var = driver.variables.new()
    var.name = 'value'
    var.targets[0].id = rig
    var.targets[0].data_path = f'["{prop}"]'
    driver.expression = expression


def light(col, rig, name, kind, pos, color, day, evening, size, aim=None):
    data = bpy.data.lights.new(name, kind)
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    obj.location = pos
    data.color = color
    if kind == 'AREA':
        data.shape, data.size = 'DISK', size
    else:
        data.shadow_soft_size = size
    if aim:
        obj.rotation_euler = (Vector(aim)-obj.location).to_track_quat('-Z','Y').to_euler()
    prop_driver(data, 'energy', rig, 'Evening', f'{day} + value * ({evening} - {day})')
    return data


def switched_pear_lights(rig):
    # The three coloured spotlights can also be explicitly switched on in daylight.
    for i in range(1, 4):
        for prefix, normal_watts, day_watts, night_watts in (
                ('Pear uplight', 130, 780, 760), ('Pear trunk', 15, 22, 32)):
            data = bpy.data.objects[f'{prefix} {i}'].data
            driver = data.animation_data.drivers.find('energy').driver
            if 'holiday' not in driver.variables:
                var = driver.variables.new()
                var.name = 'holiday'
                var.targets[0].id = rig
                var.targets[0].data_path = '["Tricolour"]'
            driver.expression = (f'{normal_watts}*value*(1-holiday) + '
                                 f'holiday*({day_watts}+value*({night_watts}-{day_watts}))')

        # Fill the blossom from beneath the outer branches. White petals pick up the
        # light directly, while the car and glazing retain their real reflections.
        x = g.pear_positions[i-1]
        colour = ((1,.014,.025), (.89,.96,1), (.018,.105,1))[i-1]
        fill = light(bpy.data.collections['Diorama lighting'], rig, f'Pear crown wash {i}',
                     'SPOT', (x-.22,-3.84,1.58), colour, 0, 0, .23, (x,-3.02,3.04))
        fill.spot_size, fill.spot_blend = 1.65, .86
        action = fill.animation_data.drivers.find('energy').driver
        switch = action.variables.new()
        switch.name = 'holiday'
        switch.targets[0].id = rig
        switch.targets[0].data_path = '["Tricolour"]'
        action.expression = 'holiday*(470+value*210)'

        # Soft second-bounce light reaches petals above the first fork. Linking it to
        # this tree keeps the red and blue crowns distinct even where branches overlap.
        name = f'Pear blossom bounce {i}'
        bounce = light(bpy.data.collections['Diorama lighting'], rig, name, 'POINT',
                       (x-.10,-3.39,2.95), colour, 0, 0, .34)
        receivers = bpy.data.collections.new(name)
        receivers.objects.link(bpy.data.objects[f'Flowering pear {i}'])
        bpy.data.objects[name].light_linking.receiver_collection = receivers
        driver = bounce.animation_data.drivers.find('energy').driver
        switch = driver.variables.new()
        switch.name = 'holiday'
        switch.targets[0].id = rig
        switch.targets[0].data_path = '["Tricolour"]'
        driver.expression = 'holiday*(75+value*90)'


def lighting(col, rig):
    light(col,rig,'Late sun','AREA',(-12,-13,20),(1,.84,.66),4200,610,8,(-1,4,0))
    light(col,rig,'Sky fill','AREA',(10,-5,14),(.61,.78,1),1710,280,13,(0,5,1))
    light(col,rig,'Canal rim','AREA',(-4,22,16),(.90,.85,.76),3140,375,10,(-1,8,1))
    light(col,rig,'Slate and foliage rim','AREA',(13,9.5,12.5),(.72,.82,1),715,570,6,(2,5.5,6))
    # Keep the fill below the eaves so its emitter cannot cross the roof.
    skylight = light(col,rig,'Pergola skylight','AREA',(4.78,4.5,4.35),(.97,.85,.69),
                     295,11,1.85,(4.78,4.5,0))
    skylight.shape, skylight.size_y = 'RECTANGLE', 4.55
    for i,(x,y,z,power) in enumerate(g.lamps):
        if i == 0:  # The street-face lantern is mounted on the outer gatepost.
            x,y = GATE_POST_X,g.gy-.10
        pear = i >= len(g.lamps)-3
        name = f'Pear uplight {i-len(g.lamps)+4}' if pear else f'Practical {i+1:02d}'
        if pear:
            # A shielded uplight points into its own crown.
            data = light(col,rig,name,'SPOT',(x,y,z+.05),(1,.67,.32),0,130,.09,(x-.2,y+.2,2.7))
            data.spot_size, data.spot_blend = 1.4, .75
            special = [(1,.035,.018),(.93,.95,1),(.045,.22,1)][i-len(g.lamps)+3]
            for channel, (warm, holiday) in enumerate(zip((1,.67,.32), special)):
                prop_driver(data,'color',rig,'Tricolour',f'{warm}+value*({holiday}-{warm})',channel)
        else:
            light(col,rig,name,'POINT',(x,y,z),(1,.56,.22),0,9 if i == 0 else power*32,.10)
    for i,x in enumerate(g.pear_positions):
        lamp = light(col,rig,f'Pear trunk {i+1}','POINT',(x-.23,-3.35,1.05),(1,.60,.24),0,15,.11)
        special = [(1,.035,.018),(.93,.95,1),(.045,.22,1)][i]
        for channel,(warm,holiday) in enumerate(zip((1,.60,.24),special)):
            prop_driver(lamp,'color',rig,'Tricolour',f'{warm}+value*({holiday}-{warm})',channel)
    for i,x in enumerate((-7.6,-4.8,-1.1,2.1,4.9)):
        light(col,rig,f'Dock light {i+1}','POINT',(x,EDGE+.04,DECK-.12),(1,.59,.24),0,4,.09)
    light(col,rig,'Canal lantern candle','POINT',(-8.34,20.97,DECK+.22),(1,.60,.29),0,5,.058)
    # The water-side bounce reveals the white slats under the two lit trees.
    light(col,rig,'Canal reflected fill','AREA',(-.45,24.0,2.70),(.86,.88,1),
          0,175,5.5,(-.5,19.05,1.4))
    bpy.data.objects['Canal reflected fill'].visible_glossy = False
    trees = bpy.data.collections.new('Dock tree bounce receivers')
    for i in range(len(DOCK_TREES)):
        trees.objects.link(bpy.data.objects[f'Dock hornbeam {i+1}'])
    light(col,rig,'Dock tree bounce','AREA',(.9,22.6,3.65),(1,.83,.55),
          0,250,5.3,(0,19.14,2.1))
    bpy.data.objects['Dock tree bounce'].light_linking.receiver_collection = trees
    light(col,rig,'Veranda reading light','POINT',(2.50,10.52,1.49),(1,.52,.19),0,38,.14)
    light(col,rig,'Veranda table light','POINT',(-1.72,11.05,2.25),(1,.62,.28),0,55,.28)
    for i,(x,y) in enumerate([(-7.9,20.06),(-4.6,20.07),(4.64,20.09)]):
        light(col,rig,f'Border uplight {i+1}','POINT',(x,y,.22),(1,.55,.18),0,30,.075)
    for i,(x,y) in enumerate(DOCK_TREES + FENCE_TREES + GARDEN_TREES):
        # A narrow pool grazes each trunk and reaches into the canopy above.
        lamp = light(col,rig,f'Tree uplight {i+1}','SPOT',(x+.28,y+.62,.09),
                     (1,.67,.32),0,235 if i < len(DOCK_TREES) else 160,.085,(x,y,2.15))
        lamp.spot_size, lamp.spot_blend = 1.35,.83
    for i, (x,y,z) in enumerate([(-7.25,1.86,2.13),(-4.55,1.86,2.16),(3.42,11.9,1.8)]):
        light(col,rig,f'Garden pool {i+1}','POINT',(x,y,z),(1,.60,.27),0,34,.14)


def build(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    model = collection('Property')
    controls = collection('Art direction')
    rig = bpy.data.objects.new('House settings', None)
    controls.objects.link(rig)
    rig.empty_display_type, rig.empty_display_size = 'CUBE', .25
    for name, value in [('Evening',True),('Tesla at home',True),('Dutch flag',False),
                         ('Tricolour',False),('Garage cutaway',False)]:
        rig[name] = value
    rig['Kerb bin'] = 0
    rig.id_properties_ui('Kerb bin').update(min=0,max=3,description='0 stored, 1 green, 2 orange, 3 blue')
    mats = [material(i, rig) for i in range(len(SURFACES))]
    mats.extend(front_materials(rig))
    mats.extend(material(i,rig) for i in GARDEN_SURFACES)
    add_plot()
    make_front_elevation()
    equipment()
    build_rear_rooms()
    make_forecourt()
    make_garden_borders()
    garden_fences()
    for name, rows in g.groups.items():
        obj = object_mesh(name, rows, mats, model)
        finish_forecourt(obj)
        finish_pergola(obj)
        finish_fence(obj)
        if name in ('Waterside furniture','Veranda frame and glass','side pergola'):
            bevel = obj.modifiers.new('Softened edges', 'BEVEL')
            bevel.width, bevel.segments = .009, 2
            bevel.harden_normals = True
        switch = {'Dutch flag':('Dutch flag','1-value'),
                  'Garage wall panel':('Garage cutaway','value')}.get(name)
        if switch:
            prop_driver(obj,'hide_render',rig,*switch)
            prop_driver(obj,'hide_viewport',rig,*switch)
        if name.startswith('Kliko '):
            finish_bin(obj)
            index = ['Green','Orange','Blue'].index(name.split()[1])+1
            for axis, distance in [(0,KERB_X-BIN_X),(1,KERB_Y-(FIRST_BIN_Y+(index-1)*BIN_SPACING))]:
                prop_driver(obj,'location',rig,'Kerb bin',f'{distance}*(value=={index})',axis)
    equipment_labels()
    vehicle = collection('Vehicle')
    car = parked_car(vehicle)
    add_charging_lead(rig, car, model)
    for path in ('hide_render', 'hide_viewport'):
        prop_driver(car,path,rig,'Tesla at home','1-value')
    studio = collection('Diorama lighting')
    lighting(studio, rig)
    switched_pear_lights(rig)
    roof_controls(scene, rig, prop_driver)
    front_lighting(studio, rig, light)
    window_lighting(studio, rig, light)
    add_shades(scene)
    floor(studio)
    driveway_lights(studio, model, vehicle, rig, light)
    make_cameras(scene, collection('Camera stops and dolly'))
    scene.world = bpy.data.worlds.new('Midnight surround')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.002,.0028,.004,1)
    scene.render.engine = 'CYCLES'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = 752, 640
    scene.render.resolution_percentage, scene.render.fps = 100, 24
    scene.render.use_motion_blur = True
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.use_stamp_note = True
    scene.render.stamp_note_text = car['Model credit']
    scene.render.use_stamp_filename = False
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.overlay.show_overlays = False
                shading = area.spaces.active.shading
                shading.color_type = 'VERTEX'
                shading.type = 'MATERIAL'
                shading.use_scene_lights = True
                shading.use_scene_world = True
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.context.preferences.filepaths.save_version = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output.resolve()), compress=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=HERE/'house.blend')
    build(parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []).output)
