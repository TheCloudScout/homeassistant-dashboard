"""A removable garage roof and the five pieces of equipment visible from the Energy camera."""

import geometry as g

ROOF_PARTS = ('Garage roof and PV', 'Garage roof coping and ballast', 'Garage tent mounting rails', 'Garage utility window set')
CONTROL = 'Garage roof cutaway'


# Outer garage wall. The Energy camera sees positive Y towards the left of the frame.
WALL_X = -7.40
INVERTER_Y = (7.12, 6.14, 5.16)
BATTERY_Y = (6.81, 5.47)
BATTERY_X = -6.12


def equipment():
    # Keep the garage facade and the separate wall cutout available from other views.
    roof = [row for row in g.groups['garage closed'] if min(row[2:9:3]) >= 2.89]
    g.groups['Garage roof and PV'] = roof
    g.groups['garage closed'] = [row for row in g.groups['garage closed'] if min(row[2:9:3]) < 2.89]
    if not g.groups['garage closed']:
        del g.groups['garage closed']

    # Replace the blockout equipment only. Preserve the floor and wall linings.
    g.groups['cutaway interior'] = [r for r in g.groups['cutaway interior']
                                    if r[9:12] in (g.rgb('E2B689'), g.rgb('BDAC92'), g.rgb('BD896D'), g.rgb('D8B184'))]
    g.group('Garage service board')
    g.box(WALL_X-.055, 4.65, .19, WALL_X+.045, 7.64, 2.19, '999C99')
    for phase, y in enumerate(INVERTER_Y, 1):
        g.group(f'Victron inverter L{phase}')
        x = WALL_X + .05
        g.box(x, y-.43, .95, x+.57, y+.43, 2.06, '185987')
        g.box(x+.54, y-.41, 1.08, x+.595, y+.41, 2.072, '337FA8')
        g.box(x+.015, y-.425, 2.06, x+.59, y+.425, 2.09, '2C749D')
        g.box(x+.475, y-.393, 2.09, x+.509, y+.393, 2.099, 'E99B3E')
        for k in range(6):
            xx = x+.034+.031*k
            g.box(xx, y-.301, 2.09, xx+.011, y+.301, 2.097, '19394E')
        for yy in (y-.32,y+.32):
            g.beam((x+.53,yy,2.09),(x+.53,yy,2.102),.014,'AEB9BA',n=10)
        g.box(x+.596, y-.23, 1.41, x+.605, y+.23, 1.57, '263C4A')
        for offset in (-.17,.17):
            g.line([(x+.37,y+offset,.96), (x+.37,y+offset,.76),
                    (x+.08,y+offset,.64)],.025,'393F42',n=8)
    for number, y in enumerate(BATTERY_Y, 1):
        g.group(f'Garage battery {number}')
        x = BATTERY_X
        g.box(x-.40,y-.53,.125,x+.40,y+.53,.20,'363D40')
        g.box(x-.414,y-.55,.20,x+.415,y+.55,1.14,'4D555B')
        g.box(x-.426,y-.56,1.14,x+.427,y+.56,1.19,'747F83')
        for yy in (y-.44,y+.44):
            g.box(x-.15,yy-.026,1.19,x+.15,yy+.026,1.216,'343C40')
        for yy,colour in ((y-.43,'AA5149'),(y+.43,'282F32')):
            g.beam((x+.31,yy,1.19),(x+.31,yy,1.243),.042,colour,n=14)
        g.box(x-.37,y-.36,1.19,x-.32,y+.36,1.201,'41494B')


def equipment_labels():
    import math
    import bpy
    ink = bpy.data.materials.new('Equipment label ink')
    ink.diffuse_color = (.018, .033, .043, 1)
    for i in range(5):
        phase = i<3
        y = INVERTER_Y[i] if phase else BATTERY_Y[i-3]
        text = f'L{i+1}' if phase else f'BAT {i-2}'
        curve = bpy.data.curves.new(text, 'FONT')
        curve.body, curve.align_x, curve.align_y = text, 'CENTER', 'CENTER'
        curve.size = .115 if phase else .16
        curve.materials.append(ink)
        label = bpy.data.objects.new('Equipment label '+text, curve)
        bpy.data.collections['Property'].objects.link(label)
        label.location = (WALL_X+.39 if phase else BATTERY_X, y, 2.095 if phase else 1.196)
        label.rotation_euler.z = -math.pi/2


def roof_controls(scene, rig, driver):
    import bpy
    rig[CONTROL] = False
    for name in ROOF_PARTS:
        obj = bpy.data.objects[name]
        for prop in ('hide_render', 'hide_viewport'):
            driver(obj, prop, rig, CONTROL, 'value')
    data = bpy.data.lights.new('Garage cutaway work light', 'AREA')
    data.energy, data.shape, data.size, data.color = 110, 'DISK', 4.2, (.90, .96, 1)
    lamp = bpy.data.objects.new(data.name, data)
    bpy.data.collections['Diorama lighting'].objects.link(lamp)
    lamp.location=(-5.7, 6.1, 3.8)
    driver(data, 'energy', rig, CONTROL, 'value*110')
