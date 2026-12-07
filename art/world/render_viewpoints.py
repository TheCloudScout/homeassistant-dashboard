"""Render steady views and encode a forward-playing MP4 in each direction."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from camera_motion import EDGES, PATH_FPS, install_moves
from sunshades import BASELINE, set_shades
from viewpoints import install_viewpoints


MOVIE_FPS = 30
MOVE_SPEED = 2


def retime_move(camera):
    """Keep the saved camera path, focus and lens in sync at the approved movie speed."""
    intervals = camera['Last frame'] - 1
    movie_intervals = max(1, round(intervals * MOVIE_FPS / (PATH_FPS * MOVE_SPEED)))
    def movie_frame(frame):
        return 1 + (frame - 1) * movie_intervals / intervals

    for owner in (camera, camera.data):
        animation = owner.animation_data
        bag = animation.action.layers[0].strips[0].channelbag(animation.action_slot)
        for curve in bag.fcurves:
            for key in curve.keyframe_points:
                # Scale the handles as well for curves edited by hand in Blender.
                left, right = movie_frame(key.handle_left.x), movie_frame(key.handle_right.x)
                key.co.x = movie_frame(key.co.x)
                key.handle_left.x, key.handle_right.x = left, right
            curve.update()
        owner.update_tag()
    camera['Last frame'] = 1 + movie_intervals


def still(scene, camera, destination):
    if destination.is_file():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    scene.camera = camera
    staging = destination.with_suffix('.rendering.png')
    scene.render.filepath = str(staging)
    bpy.ops.render.render(write_still=True)
    staging.replace(destination)


def ffmpeg(args):
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-y', *args],
                   check=True)


def encode_move(folder, destination, fps, credit, reverse=False):
    filters = 'scale=out_color_matrix=bt709,format=yuv420p'
    if reverse:
        filters += ',reverse'
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.encode-') as tmp:
        staged = Path(tmp) / destination.name
        ffmpeg(['-framerate', str(fps), '-start_number', '0', '-i', str(folder / '%04d.png'),
                '-vf', filters, '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
                '-g', '8', '-bf', '0',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'iec61966-2-1',
                '-profile:v', 'main', '-metadata', 'comment=' + credit, '-movflags', '+faststart',
                str(staged)])
        staged.replace(destination)


def write_move_index(output):
    # A classic script also loads when the player is opened directly from Finder.
    output.mkdir(parents=True, exist_ok=True)
    names = [name for a, b in EDGES for name in (f'{a}--{b}', f'{b}--{a}')]
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        index = Path(tmp) / 'moves.js'
        index.write_text('const recordedMoves = new Set(' + json.dumps(names, indent=2) + ');\n')
        index.replace(output / 'moves.js')


def render_mode(scene, cameras, motions, cache, output, options):
    fps = scene.render.fps
    cache.mkdir(parents=True, exist_ok=True)
    views, moves = output / 'views', output / 'moves'
    views.mkdir(parents=True, exist_ok=True)
    scene.render.use_motion_blur = False
    scene.cycles.samples = options.still_samples
    for slug, camera in cameras.items():
        source = cache / 'views' / (slug + '.png')
        if options.base_views:
            published = options.base_views / output.name / 'views' / (slug + '.png')
            source.parent.mkdir(parents=True, exist_ok=True)
            if not source.exists():
                staged_source = source.with_suffix('.copying.png')
                shutil.copyfile(published, staged_source)
                staged_source.replace(source)
        else:
            still(scene, camera, source)
        staged = views / (slug + '.publishing.png')
        shutil.copyfile(source, staged)
        staged.replace(views / (slug + '.png'))
    if options.stills_only:
        return

    credit = scene.render.stamp_note_text
    # A centered exposure also looks natural when these frames play backwards.
    scene.render.motion_blur_position = 'CENTER'
    scene.render.motion_blur_shutter = 0.5
    scene.render.use_motion_blur = True
    scene.cycles.samples = options.samples
    moves.mkdir(parents=True, exist_ok=True)
    for start, end in EDGES:
        frames = cache / (start + '--' + end)
        frames.mkdir(exist_ok=True)
        moving = motions[start, end]
        intervals = moving['Last frame'] - 1
        print(f'{output.name}: {start} to {end}, {intervals + 1} frames', flush=True)
        for i in range(intervals + 1):
            path = frames / f'{i:04d}.png'
            if path.is_file():
                continue
            if i in (0, intervals):
                slug = start if i == 0 else end
                path.hardlink_to(cache / 'views' / (slug + '.png'))
                continue
            scene.frame_set(i + 1)
            still(scene, moving, path)
        encode_move(frames, moves / (start + '--' + end + '.mp4'), fps, credit)
        encode_move(frames, moves / (end + '--' + start + '.mp4'), fps, credit, reverse=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache', type=Path, help='Keep work frames here to resume an interrupted render')
    parser.add_argument('--base-views', type=Path, help='Use the existing day/evening base plates for exact movie endpoints')
    parser.add_argument('--light', choices=('day', 'evening', 'both'), default='both')
    parser.add_argument('--samples', type=int, default=24)
    parser.add_argument('--still-samples', type=int, default=64)
    parser.add_argument('--metal', action='store_true')
    parser.add_argument('--stills-only', action='store_true')
    options = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if min(options.samples, options.still_samples) < 1:
        parser.error('Sample counts must be positive')
    if not options.stills_only and not shutil.which('ffmpeg'):
        parser.error('FFmpeg with libx264 is required to encode the moves')
    scene = bpy.context.scene
    cameras = install_viewpoints(scene)
    motions = {(cam['From viewpoint'], cam['To viewpoint']): cam for cam in scene.objects
               if cam.type == 'CAMERA' and 'From viewpoint' in cam and 'To viewpoint' in cam}
    if not options.stills_only and not EDGES.keys() <= motions.keys():
        motions = install_moves(scene, cameras)
    if options.metal:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.refresh_devices()
        if not any(d.type == 'METAL' for d in prefs.devices):
            parser.error('No Metal device available')
        for device in prefs.devices:
            device.use = device.type == 'METAL'
        scene.cycles.device = 'GPU'
    # Retaining Cycles data across camera frames can turn vertex-colored foliage black.
    scene.render.use_persistent_data = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.compression = 25
    scene.render.resolution_percentage = 100
    scene.render.fps, scene.render.fps_base = MOVIE_FPS, 1
    if not options.stills_only:
        for pair in EDGES:
            retime_move(motions[pair])
    rig = bpy.data.objects['House settings']
    if 'Cube open (%)' not in rig:
        raise ValueError('Render a scene with the patio screens and Cube awning installed.')
    rig['Tesla at home'] = True
    rig['Car plugged in'] = False
    rig['Garage cutaway'] = False
    rig['Garage roof cutaway'] = False
    rig['Kerb bin'] = 0
    rig['Dutch flag'] = False
    rig['Tricolour'] = False
    set_shades(rig, *BASELINE)
    blend = Path(bpy.data.filepath)
    modes = ('day', 'evening') if options.light == 'both' else (options.light,)
    signature = hashlib.sha256()
    for file in [Path(__file__), HERE/'viewpoints.json', HERE/'viewpoints.py', HERE/'camera_motion.py']:
        signature.update(file.read_bytes())
    signature.update(json.dumps([str(blend.resolve()), blend.stat().st_mtime_ns, options.samples,
                                 options.still_samples, options.metal, scene.render.resolution_x,
                                 scene.render.resolution_y]).encode())
    if options.base_views:
        for mode in modes:
            for slug in sorted(cameras):
                plate = options.base_views / mode / 'views' / (slug + '.png')
                if not plate.is_file():
                    parser.error(f'Missing base view: {plate}')
                signature.update(hashlib.sha256(plate.read_bytes()).digest())
    with tempfile.TemporaryDirectory(prefix='house-viewpoints-') as tmp:
        root = options.cache.resolve() if options.cache else Path(tmp)
        for mode in modes:
            rig['Evening'] = mode == 'evening'
            rig.update_tag()
            scene.frame_set(scene.frame_start)
            render_mode(scene, cameras, motions, root/signature.hexdigest()[:16]/mode,
                        options.output.resolve()/mode, options)
    if not options.stills_only:
        write_move_index(options.output.resolve())


if __name__ == '__main__':
    main()
