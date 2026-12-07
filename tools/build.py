"""Publish the approved house stills and registered overlays. Requires Pillow."""

import argparse
from pathlib import Path
from shutil import copyfile

from PIL import Image, ImageChops, ImageOps
from kliko import STATES as KLIKO_STATES, collection_layers


ROOT = Path(__file__).resolve().parents[1]
STILLS = ROOT / "stills"
OVERLAYS = ROOT / "art/overlays"
PUBLIC = ROOT / "www/house"
KLIKO_LAYERS = {f"kliko-{state}" for state in KLIKO_STATES}


def load_image(path, mode):
    with Image.open(path) as image:
        return image.convert(mode)


def replacement_layer(base, variant):
    """Keep exactly the changed pixels from an approved pair of RGB stills."""
    channels = ImageChops.difference(base, variant).split()
    mask = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    mask = mask.point(lambda value: 255 if value else 0)
    layer = Image.new("RGBA", base.size)
    layer.paste(variant.convert("RGBA"), mask=mask)
    return layer


def save_overlay(layer, path, size):
    scaled = ImageOps.pad(layer, size, method=Image.Resampling.LANCZOS, color=(0, 0, 0, 0))
    scaled.save(path, optimize=True)


def publish():
    PUBLIC.mkdir(parents=True, exist_ok=True)
    copyfile(STILLS / "driveway-away.png", PUBLIC / "driveway.png")
    for name in ("canal", "pergola"):
        copyfile(STILLS / f"{name}.png", PUBLIC / f"{name}.png")

    base = load_image(PUBLIC / "driveway.png", "RGB")
    for name, still in [("tesla", "driveway"), ("garage-cutaway", "garage-cutaway-away")]:
        variant = load_image(STILLS / f"{still}.png", "RGB")
        replacement_layer(base, variant).save(PUBLIC / f"{name}.png", optimize=True)

    with Image.open(ROOT / "art/masters/driveway-away.png") as master:
        master_size = master.size
    for name, layer in collection_layers(ROOT / "art/sources/kliko", master_size):
        save_overlay(layer, PUBLIC / f"{name}.png", base.size)
    for source in sorted(OVERLAYS.glob("*.png")):
        if source.stem in {"driveway", "canal", "pergola", "tesla", "garage-cutaway"} | KLIKO_LAYERS:
            raise ValueError(f"{source.name} is reserved for an original scene or layer")
        with Image.open(source) as layer:
            if layer.size != master_size or layer.mode != "RGBA":
                raise ValueError(f"{source.name} must be an RGBA PNG on the {master_size} master canvas")
            save_overlay(layer, PUBLIC / source.name, base.size)


def preview(names, destination):
    available = {"tesla", "garage-cutaway"} | KLIKO_LAYERS | {p.stem for p in OVERLAYS.glob("*.png")}
    if unknown := set(names) - available:
        raise ValueError(f"Unknown layers: {', '.join(sorted(unknown))}")
    if len(KLIKO_LAYERS.intersection(names)) > 1:
        raise ValueError("Choose one kliko collection state at a time")
    scene = load_image(PUBLIC / "driveway.png", "RGBA")
    for name in names:
        scene.alpha_composite(load_image(PUBLIC / f"{name}.png", "RGBA"))
    scene.convert("RGB").save(destination, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, help="Also save a composite PNG to this path.")
    parser.add_argument("layers", nargs="*", help="Layer names, listed from back to front.")
    args = parser.parse_args()
    if args.layers and not args.preview:
        parser.error("Specify --preview FILE when listing layers")
    publish()
    if args.preview:
        preview(args.layers, args.preview)
