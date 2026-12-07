"""Pack stationary Cycles changes into registered, full-canvas transparent PNGs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from garage_section import garage_section


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGB'))


def changed_layer(base, current, region_mask=None):
    # Identical samples and camera poses keep most pixels identical. Suppress isolated
    # denoiser speckles, but retain antialiasing and the softer shadows beside a change.
    distance = np.abs(current.astype(np.int16)-base).max(axis=2).astype('uint8')
    difference = Image.fromarray(distance)
    coherent = np.asarray(difference.filter(ImageFilter.MedianFilter(3))) > 5
    if coherent.sum() < 12:
        return None
    region = Image.fromarray(coherent.astype('uint8')*255).filter(ImageFilter.MaxFilter(11))
    mask = (np.asarray(region)>0) & (np.asarray(difference.filter(ImageFilter.MaxFilter(3)))>1)
    if region_mask is not None:
        mask &= region_mask
        if not mask.any():
            return None
    rgba = np.zeros((*mask.shape, 4), dtype='uint8')
    rgba[mask, :3] = current[mask]
    rgba[mask, 3] = 255
    return Image.fromarray(rgba)


def pack_camera(folder, dest, view, evening, winter=False):
    base = pixels(folder/'base.png').astype(np.int16)
    size = (base.shape[1], base.shape[0])
    entries, seen = {}, {}

    def save(key, layer):
        if layer is None:
            return
        digest = hashlib.sha256(layer.tobytes()).digest()
        if digest not in seen:
            dest.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest, prefix='.pack-') as tmp:
                staged = Path(tmp)/(key+'.png')
                layer.save(staged, format='PNG', optimize=True)
                staged.chmod(0o644)
                staged.replace(dest/staged.name)
            seen[digest] = key
        entries[key] = seen[digest]

    if winter:
        view.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=view.parent) as tmp:
            staged = Path(tmp)/view.name
            shutil.copyfile(folder/'base.png', staged)
            staged.replace(view)
    elif view.is_file():
        bounds = Image.new('L', size)
        draw = ImageDraw.Draw(bounds)
        for x0,y0,x1,y1 in json.loads((folder/'parked-bounds.json').read_text()):
            draw.rectangle((x0*size[0]-6,y0*size[1]-6,x1*size[0]+6,y1*size[1]+6),fill=255)
        if bounds.getbbox():
            save('parked-detail', changed_layer(pixels(view).astype(np.int16),
                                               base.astype(np.uint8), np.asarray(bounds)>0))
    flag_region = Image.new('L',size)
    draw = ImageDraw.Draw(flag_region)
    for polygon in json.loads((folder/'flag-footprint.json').read_text()):
        draw.polygon([tuple(pt) for pt in polygon], fill=255)
    flag_region = np.asarray(flag_region.filter(ImageFilter.MaxFilter(9)))>0
    for file in sorted(folder.glob('*.png')):
        if file.stem in ('base','combined-check','garage-open'):
            continue
        save(file.stem,changed_layer(base,pixels(file),flag_region if file.stem=='flag' else None))
    cable = folder/'cable'
    if cable.is_dir():
        footprint = json.loads((cable/'footprint.json').read_text())
        bounds = Image.new('L', size)
        draw = ImageDraw.Draw(bounds)
        for i in range(2,len(footprint),2):
            indices = (i-2,i-1,i+1,i)
            draw.polygon([tuple(footprint[k]) for k in indices], fill=255)
        # Catch the soft contact shadows and the lens blur at the rear of the car.
        region = np.asarray(bounds.filter(ImageFilter.MaxFilter(19)))>0
        for file in sorted(cable.glob('*.png')):
            unplugged = folder/('base.png' if file.stem=='stored' else 'home-'+file.name)
            save('cable-'+file.stem, changed_layer(pixels(unplugged),pixels(file),region))
    if folder.name=='energy':
        section = folder/'section'
        projection = json.loads((section/'projection.json').read_text())
        with Image.open(section/'interior.png') as interior:
            roof = Image.fromarray(base.astype('uint8')) if winter else None
            save('garage-open', garage_section(interior, projection, evening, snow_plate=roof))
    return entries


def pack(raw, output, winter=False):
    index = {}
    viewpoints = Path(__file__).resolve().parents[1]/'art/world/viewpoints.json'
    cameras = json.loads(viewpoints.read_text())['views']
    manifest = output/'states.js'
    prefix = 'const houseStateLayers = '
    previous = json.loads(manifest.read_text().removeprefix(prefix).rstrip(';\n')) if manifest.exists() else {}
    for mode in ('day', 'evening'):
        index[mode] = {}
        for camera in cameras:
            folder = raw/mode/camera
            dest = output/mode/'states'/camera
            view = output/mode/'views'/(camera+'.png')
            index[mode][camera] = pack_camera(folder, dest, view, mode=='evening', winter=winter)
    with tempfile.TemporaryDirectory(dir=output, prefix='.pack-') as tmp:
        staged = Path(tmp)/manifest.name
        staged.write_text(prefix+json.dumps(index, indent=2, sort_keys=True)+';\n')
        staged.replace(manifest)
    for mode, cameras in previous.items():
        for camera, entries in cameras.items():
            obsolete = set(entries.values()) - set(index[mode].get(camera, {}).values())
            for name in obsolete:
                (output/mode/'states'/camera/(name+'.png')).unlink(missing_ok=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--winter', action='store_true',
                        help='Publish the matching winter base plates and snow at the roof cut')
    args=parser.parse_args()
    pack(args.raw, args.output, winter=args.winter)
