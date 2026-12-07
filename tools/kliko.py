"""Place the same three bin cutouts in their parking slots or at the kerb."""

from PIL import Image, ImageChops, ImageFilter, ImageOps


# Coordinates refer to the full-size driveway master. Paint from back to front.
PARKED = {"blue": (142, 720), "orange": (177, 752), "green": (212, 785)}
PASSAGE_ORIGIN = (45, 598)
KERB = (462, 1004)
STATES = ("stored", "green", "orange", "blue")


def collection_layers(sources, canvas_size):
    with Image.open(sources / "passage.png") as passage:
        background = Image.new("RGBA", canvas_size)
        background.alpha_composite(passage, PASSAGE_ORIGIN)
    with Image.open(sources / "foreground-mask.png") as mask:
        visible = Image.new("L", canvas_size, 255)
        visible.paste(ImageOps.invert(mask), PASSAGE_ORIGIN)

    bins = {}
    for colour in PARKED:
        with Image.open(sources / f"{colour}.png") as image:
            bins[colour] = image.convert("RGBA")

    for collection in STATES:
        layer = background.copy()
        parked = Image.new("RGBA", canvas_size)
        for colour, position in PARKED.items():
            if colour != collection:
                sprite = bins[colour].resize((45, 71), Image.Resampling.LANCZOS)
                parked.alpha_composite(sprite, position)
        parked.putalpha(ImageChops.multiply(parked.getchannel("A"), visible))
        layer.alpha_composite(parked)

        if collection != "stored":
            sprite = bins[collection].resize((49, 78), Image.Resampling.LANCZOS)
            # Flatten the footprint onto the paving under the two wheels.
            footprint = sprite.getchannel("A").resize((53, 12), Image.Resampling.LANCZOS)
            shadow = Image.new("L", (67, 26))
            shadow.paste(footprint, (7, 7))
            shadow = shadow.filter(ImageFilter.GaussianBlur(2.8)).point(lambda p: round(p * 0.55))
            contact = Image.new("RGBA", shadow.size)
            contact.putalpha(shadow)
            layer.alpha_composite(contact, (KERB[0] - 5, KERB[1] + 64))
            layer.alpha_composite(sprite, KERB)
        yield f"kliko-{collection}", layer
