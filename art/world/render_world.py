"""Render review stills or the animation from the open .blend, then encode the moves."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import bpy


def render(scene, camera, path):
    obj = bpy.data.objects[camera]
    if obj.type != 'CAMERA':
        raise ValueError(f'{camera} must be a camera stop')
    scene.camera = obj
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def encode(frames, destination, scene, reverse=False):
    fps = scene.render.fps / scene.render.fps_base
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-framerate', str(fps),
           '-start_number', str(scene.frame_start), '-i', str(frames/'%04d.png')]
    if reverse:
        cmd += ['-vf', 'reverse']
    if scene.render.use_stamp_note:
        cmd += ['-metadata', 'comment='+scene.render.stamp_note_text]
    subprocess.run(cmd + ['-an','-c:v','libx264','-preset','slow','-crf','19',
                          '-pix_fmt','yuv420p','-profile:v','main','-level','3.1',
                          '-movflags','+faststart',str(destination)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--light', choices=('day','evening','both'), default='both')
    parser.add_argument('--movie', action='store_true', help='Render all frames and both directions')
    parser.add_argument('--details', action='store_true', help='Also render the waterfront, Cube, kitchen, roof array, Highland and paving details')
    parser.add_argument('--metal', action='store_true', help='Use the Metal GPU on macOS')
    parser.add_argument('--samples', type=int, help='Override the saved Cycles sample count')
    parser.add_argument('--percent', type=int, default=100, help='Output size as a percentage of the saved size')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    scene = bpy.context.scene
    if args.movie and not shutil.which('ffmpeg'):
        parser.error('--movie requires ffmpeg on PATH')
    if args.metal:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.refresh_devices()
        if not any(d.type == 'METAL' for d in prefs.devices):
            parser.error('No Metal GPU available')
        for device in prefs.devices:
            device.use = device.type == 'METAL'
        scene.cycles.device = 'GPU'
    if args.percent < 1 or (args.samples is not None and args.samples < 1):
        parser.error('Size percentage and sample count must be positive')
    if args.samples is not None:
        scene.cycles.samples = args.samples
    # Keep both dimensions even so the stills and yuv420p video have the same canvas.
    for axis in ('resolution_x', 'resolution_y'):
        pixels = getattr(scene.render, axis) * args.percent // 100
        setattr(scene.render, axis, max(2, pixels - pixels % 2))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.use_persistent_data = True
    scene.render.image_settings.compression = 25
    rig = bpy.data.objects['House settings']
    for mode in (('day','evening') if args.light == 'both' else (args.light,)):
        folder = args.output.resolve()/mode
        folder.mkdir(parents=True, exist_ok=True)
        rig['Evening'] = mode == 'evening'
        rig.update_tag()
        scene.frame_set(scene.frame_start)
        with tempfile.TemporaryDirectory(dir=folder, prefix='.render-') as tmp:
            staged = Path(tmp)
            if args.details:
                for name, filename in (('Waterfront detail','waterfront'),('Cube detail','cube'),
                                       ('Kitchen from garden','kitchen'),('Main roof array','roof'),
                                       ('Highland detail','highland')):
                    render(scene, name, staged/(filename+'.png'))
                # The parking helper exposes both edges of all seven slabs in the plan.
                parked = rig['Tesla at home']
                try:
                    rig['Tesla at home'] = False
                    rig.update_tag()
                    scene.frame_set(scene.frame_start)
                    render(scene, 'Driveway paving', staged/'paving.png')
                finally:
                    rig['Tesla at home'] = parked
                    rig.update_tag()
                    scene.frame_set(scene.frame_start)
            render_mode(scene, staged, args.movie)
            for asset in staged.iterdir():
                asset.replace(folder/asset.name)


def render_mode(scene, folder, movie):
    render(scene, 'Canal', folder/'canal.png')
    if not movie:
        for name in ('Driveway','Pergola'):
            render(scene, name, folder/(name.lower()+'.png'))
        return
    with tempfile.TemporaryDirectory(prefix='house-frames-') as tmp:
        frames = Path(tmp)
        scene.camera = bpy.data.objects['Driveway to pergola']
        scene.render.filepath = str(frames/'####')
        bpy.ops.render.render(animation=True)
        # Reuse the actual endpoint frames for an exact handoff between video and still.
        shutil.copyfile(frames/f'{scene.frame_start:04}.png', folder/'driveway.png')
        shutil.copyfile(frames/f'{scene.frame_end:04}.png', folder/'pergola.png')
        for name, reverse in [('driveway-pergola',False),('pergola-driveway',True)]:
            encode(frames, folder/(name+'.mp4'), scene, reverse)


if __name__ == '__main__':
    main()
