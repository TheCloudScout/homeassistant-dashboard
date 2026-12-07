"""Render matching day and night stills from the six saved house viewpoints."""

import argparse
from pathlib import Path
import sys

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--views', nargs='+')
    parser.add_argument('--samples', type=int, default=96)
    parser.add_argument('--percent', type=int, default=200)
    parser.add_argument('--metal', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])

    scene = bpy.context.scene
    if scene.get('Season') != 'Winter':
        parser.error('Open the winter scene before rendering these views.')
    cameras = {obj['Viewpoint']: obj for obj in scene.objects if obj.type=='CAMERA' and 'Viewpoint' in obj}
    names = args.views or sorted(cameras)
    if set(names)-cameras.keys() or args.samples<1 or args.percent<1:
        parser.error('Check the viewpoint, sample count and output scale.')
    if args.metal:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.refresh_devices()
        for device in prefs.devices: device.use = device.type=='METAL'
        if not any(d.use for d in prefs.devices): parser.error('No Metal GPU found.')
        scene.cycles.device = 'GPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.use_motion_blur = False
    scene.render.use_persistent_data = False
    scene.render.resolution_percentage = args.percent
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    rig = scene.objects['House settings']
    for light in ('day','night'):
        rig['Evening'] = light=='night'
        rig.update_tag()
        scene.frame_set(scene.frame_start)
        folder = args.output.resolve()/light
        folder.mkdir(parents=True,exist_ok=True)
        for name in names:
            scene.camera = cameras[name]
            path = folder/(name+'.png')
            temp = path.with_suffix('.rendering.png')
            scene.render.filepath = str(temp)
            bpy.ops.render.render(write_still=True)
            temp.replace(path)

if __name__=='__main__':
    main()
