"""Render stationary dashboard states from the six saved camera poses."""

import argparse
from itertools import product
import json
from pathlib import Path
import shutil
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from render_viewpoints import still
from sunshades import BASELINE, PRESETS, set_shades
from viewpoints import install_viewpoints
from ev_cable import CONTROL as PLUGGED_IN, LEAD, PORT

FRONT = ('main-overview', 'car', 'energy')
BINS = ('stored', 'green', 'orange', 'blue')


def configure(rig, scene, *, home=True, bin_name='stored', coloured=False, flag=False,
              roof=False, shades=BASELINE, plugged=False):
    rig['Tesla at home'] = home
    rig[PLUGGED_IN] = plugged and home
    rig['Kerb bin'] = BINS.index(bin_name)
    rig['Tricolour'] = coloured
    rig['Dutch flag'] = flag
    rig['Garage cutaway'] = False
    rig['Garage roof cutaway'] = roof
    set_shades(rig, *shades)
    scene.frame_set(scene.frame_start)
    bpy.context.view_layer.update()


def garage_anchors(scene, camera):
    result = {}
    for name in ('Victron inverter L1', 'Victron inverter L2', 'Victron inverter L3',
                 'Garage battery 1', 'Garage battery 2'):
        obj = scene.objects[name]
        corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        top = max(p.z for p in corners)
        center = sum((p for p in corners if abs(p.z-top)<.0001), Vector()) / 4
        ndc = world_to_camera_view(scene, camera, center)
        result[name] = {'x':round(ndc.x, 5), 'y':round(1-ndc.y, 5)}
    return {'view':'energy', 'origin':'top-left', 'units':'fraction of rendered image',
            'width':scene.render.resolution_x, 'height':scene.render.resolution_y, 'equipment':result}


def flag_footprint(scene, camera, dest):
    # A thin pole can project in front of several windows and branches. Keep its
    # overlay confined to the cloth and pole that this camera can actually see.
    deps = bpy.context.evaluated_depsgraph_get()
    obj = scene.objects['Dutch flag'].evaluated_get(deps)
    eye = camera.matrix_world.translation
    width, height = scene.render.resolution_x, scene.render.resolution_y
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    film = [world_to_camera_view(scene, camera, p) for p in points]
    polygons = []
    for face in obj.data.polygons:
        projected = [film[i] for i in face.vertices]
        if (max(p.z for p in projected)<=0 or
                any(max(p[axis] for p in projected)<0 or min(p[axis] for p in projected)>1
                    for axis in (0, 1))):
            continue
        direction = obj.matrix_world @ face.center - eye
        hit, _, _, _, first, _ = scene.ray_cast(deps, eye, direction.normalized())
        if hit and first.original == obj.original:
            polygons.append([(round(p.x*width, 2), round((1-p.y)*height, 2)) for p in projected])
    (dest/'flag-footprint.json').write_text(json.dumps(polygons)+'\n')
    return bool(polygons)


def parked_bounds(scene, camera):
    # Old and new camera moves can share the same steady plates. Confine the
    # parked-bin update to the passage, including a few pixels of contact shadow.
    deps = bpy.context.evaluated_depsgraph_get()
    eye = camera.matrix_world.translation
    boxes = []
    for colour in ('Blue','Orange','Green'):
        obj = scene.objects['Kliko '+colour].evaluated_get(deps)
        corners = [world_to_camera_view(scene,camera,obj.matrix_world @ Vector(p))
                   for p in obj.bound_box]
        box = [min(p.x for p in corners),1-max(p.y for p in corners),
               max(p.x for p in corners),1-min(p.y for p in corners)]
        if box[2]<0 or box[0]>1 or box[3]<0 or box[1]>1 or max(p.z for p in corners)<=0:
            continue
        for face in list(obj.data.polygons)[::8]:
            direction = obj.matrix_world @ face.center - eye
            hit,_,_,_,first,_ = scene.ray_cast(deps,eye,direction.normalized())
            if hit and first.original == obj.original:
                boxes.append(box)
                break
    return boxes


def render_flag(scene, rig, camera, dest, roof=False):
    configure(rig, scene, flag=True, roof=roof)
    if flag_footprint(scene, camera, dest):
        still(scene, camera, dest/'flag.png')


def street_states(pose):
    # These objects share shadows and reflections. A bin can also be behind the car.
    for home, bin_name, coloured in product((True, False), BINS, (False, True)):
        if home and bin_name=='stored' and not coloured:
            continue
        key = ('home' if home else 'away')+'-'+bin_name+('-tricolour' if coloured else '')
        pose(key, home=home, bin_name=bin_name, coloured=coloured)


def cable_states(scene, rig, camera, dest):
    # Register a small patch around the wall box, cable and the shadows directly
    # beneath them. Use the same bin and tree-light state on both render plates.
    dest.mkdir(parents=True, exist_ok=True)
    car_port = scene.objects['Tesla'].matrix_world @ PORT
    points = [Vector(p) for p in LEAD] + [car_port, car_port+Vector((.29,0,.14)),
              Vector((-7.47,1.86,.57)), Vector((-7.09,2.15,1.21))]
    footprint = []
    for point in points:
        for z in (.04, point.z):
            ndc = world_to_camera_view(scene, camera, Vector((point.x,point.y,z)))
            footprint.append([round(ndc.x*scene.render.resolution_x,3),
                              round((1-ndc.y)*scene.render.resolution_y,3)])
    (dest/'footprint.json').write_text(json.dumps(footprint))
    for bin_name, coloured in product(BINS, (False,True)):
        configure(rig, scene, plugged=True, bin_name=bin_name, coloured=coloured)
        name = bin_name + ('-tricolour' if coloured else '')
        still(scene, camera, dest/(name+'.png'))


def shade_layers(pose):
    for i, (control, values) in enumerate(PRESETS.items()):
        for value in values:
            if value == BASELINE[i]:
                continue
            settings = list(BASELINE)
            settings[i] = value
            pose(control.lower()+'-'+value, shades=settings)


def section_projection(scene, camera):
    # The outline is on the physical roof plane. Project the twelve panel frames
    # separately so the illustrator can cut the PV laminate only under an actual module.
    def project(p):
        uv = world_to_camera_view(scene, camera, p)
        return [round(uv.x, 7), round(1-uv.y, 7)]

    roof = scene.objects['Garage roof and PV']
    mesh = roof.data
    paint = mesh.color_attributes['Paint'].data
    frames = []
    for face in mesh.polygons:
        if abs(face.normal.z) < .8:
            continue
        colour = paint[face.loop_start].color_srgb
        if tuple(round(v*255) for v in colour[:3]) == (76, 85, 94):
            frames.append([project(roof.matrix_world @ mesh.vertices[i].co) for i in face.vertices])
    if len(frames) != 24:
        raise ValueError(f'Expected two frame triangles for each of twelve PV panels, got {len(frames)}')
    # A shallow shoulder on each side opens into a narrower bay over the batteries.
    outline = [(-6.34,7.99),(-6.08,7.82),(-5.96,7.59),(-5.48,7.59),
               (-5.06,7.34),(-4.97,6.70),(-4.99,5.62),(-5.07,4.87),
               (-5.46,4.63),(-5.89,4.65),(-6.04,4.39),(-6.31,4.20),
               (-6.89,4.17),(-7.20,4.35),(-7.34,4.71),(-7.35,5.74),
               (-7.35,6.85),(-7.29,7.56),(-7.13,7.92),(-6.81,8.04)]
    return {'outline': [project(Vector((x,y,3.05))) for x,y in outline], 'panels': frames}


def render_mode(scene, rig, cameras, folder, shades_dir):
    for slug, camera in cameras.items():
        dest = folder/slug
        def pose(key, **settings):
            configure(rig, scene, **settings)
            still(scene, camera, dest/(key+'.png'))

        pose('base')
        (dest/'parked-bounds.json').write_text(json.dumps(parked_bounds(scene,camera)))
        render_flag(scene, rig, camera, dest)
        if slug == 'energy':
            configure(rig, scene, roof=True)
            still(scene, camera, dest/'section'/'interior.png')
            (dest/'section'/'projection.json').write_text(json.dumps(section_projection(scene, camera)))
        if slug in FRONT:
            street_states(pose)
            cable_states(scene, rig, camera, dest/'cable')
        if slug == 'sun-shades':
            shades_dir.mkdir(parents=True, exist_ok=True)
            for values in product(*PRESETS.values()):
                configure(rig, scene, shades=values)
                key = '_'.join(key.lower()+'-'+v for key, v in zip(PRESETS, values))
                cached = dest/'base.png' if values==BASELINE else dest/'combinations'/(key+'.png')
                still(scene, camera, cached)
                staged = shades_dir/(key+'.publishing.png')
                shutil.copyfile(cached, staged)
                staged.replace(shades_dir/(key+'.png'))
        else:
            shade_layers(pose)
        print('Completed states', folder.name, slug, flush=True)
    # Full-scene reference for verifying that independently applied layers register correctly.
    for slug in ('main-overview', 'energy'):
        configure(rig, scene, home=False, bin_name='orange', coloured=True, flag=True,
                  shades=('part', 'closed', 'open'))
        still(scene, cameras[slug], folder/slug/'combined-check.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True, help='Fresh work directory for this scene revision')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--light', choices=('day', 'evening', 'both'), default='both')
    parser.add_argument('--samples', type=int, default=64)
    parser.add_argument('--metal', action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.samples < 1:
        parser.error('Samples must be positive')
    scene=bpy.context.scene
    rig=bpy.data.objects['House settings']
    cams=install_viewpoints(scene)
    if args.metal:
        devices=bpy.context.preferences.addons['cycles'].preferences
        devices.compute_device_type='METAL'
        devices.refresh_devices()
        if not any(d.type=='METAL' for d in devices.devices):
            parser.error('No Metal device available')
        for d in devices.devices: d.use=d.type=='METAL'
        scene.cycles.device='GPU'
    scene.cycles.samples=args.samples
    scene.render.use_persistent_data=False
    scene.render.use_motion_blur=False
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    out=args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'garage-equipment.json').write_text(json.dumps(garage_anchors(scene, cams['energy']), indent=2)+'\n')
    for mode in (('day', 'evening') if args.light=='both' else (args.light,)):
        rig['Evening'] = mode=='evening'
        render_mode(scene, rig, cams, args.raw.resolve()/mode, out/mode/'shades')


if __name__=='__main__':
    main()
