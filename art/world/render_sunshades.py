"""Render the independent Links, Rechts and Cube shade combinations from the Sun shades camera."""

import argparse
from itertools import product
from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_states import configure
from sunshades import PRESETS
from viewpoints import install_viewpoints


def render_states(folder, modes, samples, metal):
    scene = bpy.context.scene
    rig = bpy.data.objects['House settings']
    if 'Cube open (%)' not in rig:
        raise ValueError('Rebuild house.blend with the garden sunshades before rendering.')
    camera = install_viewpoints(scene)['sun-shades']
    if metal:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'METAL'
        prefs.refresh_devices()
        if not any(d.type == 'METAL' for d in prefs.devices):
            raise RuntimeError('No Metal GPU available')
        for device in prefs.devices:
            device.use = device.type == 'METAL'
        scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.use_persistent_data = False
    scene.render.use_motion_blur = False
    for mode in modes:
        rig['Evening'] = mode == 'evening'
        out = folder / mode / 'shades'
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out, prefix='.render-') as tmp:
            for links,rechts,cube in product(*PRESETS.values()):
                configure(rig, scene, shades=(links,rechts,cube))
                scene.camera = camera
                filename = f'links-{links}_rechts-{rechts}_cube-{cube}.png'
                render_path = Path(tmp) / filename
                scene.render.filepath = str(render_path)
                bpy.ops.render.render(write_still=True)
                render_path.replace(out / filename)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--light', choices=('day','evening','both'), default='both')
    parser.add_argument('--samples', type=int, default=64)
    parser.add_argument('--metal', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.samples < 1:
        parser.error('--samples must be positive')
    render_states(args.output.resolve(), ('day','evening') if args.light == 'both' else (args.light,),
                  args.samples, args.metal)
