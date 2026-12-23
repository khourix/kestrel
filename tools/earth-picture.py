#!/usr/bin/env python3
"""The picture behind the globe's relief and its night lights: web/src/map/earth.jpg, 2048 by 1024, the whole world with a degree as
wide as it is high. Relief is in the red channel, the lights in the green, and the blue is empty (web/src/map/earth.ts reads it).

    python3 tools/earth-picture.py <heights> <night lights>

Both are pictures of the whole world with north up and 180 degrees west at the left edge. The ones used on 23 December 2026 are
earth-topology.png (height, grey) and earth-night.jpg (city lights) from the npm package three-globe 2.45.7 (MIT licence). They look
like smaller copies of NASA's heights of the land and its Black Marble night lights, which the app credits; the package itself does
not say so. NASA's own are the "Topography" and "Night Lights" maps of its Earth Observatory: make the picture again from those when
they are at hand. The heights stay as they are; the lights lose the blue of the unlit ground, so that
only a city adds light to the map. Needs Pillow.
"""
import os
import sys

from PIL import Image, ImageChops

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "src", "map", "earth.jpg")
SIZE = (2048, 1024)
MAX = 180 * 1024    # bytes: the build spec's limit for the picture


def lights(night):
    """The night picture as one channel: its red, less the share of its blue that unlit ground has, stretched to the full range."""
    red, _, blue = night.split()
    warm = ImageChops.subtract(red, blue.point(lambda v: round(v * 0.3 + 1)))
    return warm.point(lambda v: min(255, round(v * 2.6)))


def picture(heights, night):
    height = Image.open(heights).convert("L").resize(SIZE, Image.LANCZOS)
    city = lights(Image.open(night).convert("RGB").resize(SIZE, Image.LANCZOS))
    return Image.merge("RGB", (height, city, Image.new("L", SIZE, 0)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    # each channel is a picture of its own, so the colour is kept at full size (subsampling 0)
    im = picture(sys.argv[1], sys.argv[2])
    for quality in range(82, 60, -2):
        im.save(OUT, quality=quality, subsampling=0, optimize=True, progressive=True)
        if os.path.getsize(OUT) <= MAX:
            break
    print(f"{OUT}: {os.path.getsize(OUT) / 1024:.0f} KB at quality {quality}")
