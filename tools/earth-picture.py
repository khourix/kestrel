#!/usr/bin/env python3
"""The picture behind the globe's relief and its night lights: web/src/map/earth.jpg, 2048 by 1024, the whole world with a degree as
wide as it is high. Relief is in the red channel, the lights in the green, and the blue is empty (web/src/map/earth.ts reads it).

    python3 tools/earth-picture.py

It downloads NASA's two maps of the whole world and makes the picture from them. Both are free to use, with a credit:

- The heights of the land, the topography map of Blue Marble: Next Generation. "Imagery by Jesse Allen, NASA's Earth Observatory,
  using data from the General Bathymetric Chart of the Oceans (GEBCO) produced by the British Oceanographic Data Centre."
  https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/topography-bathymetry-maps/
- The lights, Black Marble 2016 in grey: light alone, without a picture of the ground under it. "NASA Earth Observatory images by
  Joshua Stevens, using Suomi NPP VIIRS data from Miguel Román, NASA GSFC."
  https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps/

Each file is known by its SHA-256, so the picture cannot be made from another one by mistake. Needs Pillow.
"""
import hashlib
import io
import os
import sys
import urllib.request

from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "src", "map", "earth.jpg")
NASA = "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/"
HEIGHTS = (NASA + "bmng/topography/gebco_08_rev_elev_5400x2700.tif", "1a4d9f6774d80b19eb0c37efd8fb3b9a36a974417c24a52e559c6645accb5965")
LIGHTS = (NASA + "imagerecords/144000/144897/BlackMarble_2016_3km_gray_geo.tif", "3c1bc09978fa6a7f2c65453460fbd290b66441389f1135c111d699816b59b926")
SIZE = (2048, 1024)
MAX = 180 * 1024    # bytes: the build spec's limit for the picture
GAIN = 1.2          # a dot of the picture holds the mean light of about 40 of NASA's, so a city comes out darker than it was

Image.MAX_IMAGE_PIXELS = 100_000_000    # the lights are 13,500 by 6,750


def fetch(url, sha256):
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        sys.exit(f"{url} is not the file this was written for: look at it, then change its SHA-256 here")
    return Image.open(io.BytesIO(data)).convert("L")


def picture(heights, lights):
    """Each channel is the mean of what lies under a dot, so a small town keeps its share of light."""
    city = lights.resize(SIZE, Image.BOX).point(lambda v: min(255, round(v * GAIN)))
    return Image.merge("RGB", (heights.resize(SIZE, Image.LANCZOS), city, Image.new("L", SIZE, 0)))


if __name__ == "__main__":
    # each channel is a picture of its own, so the colour is kept at full size (subsampling 0)
    im = picture(fetch(*HEIGHTS), fetch(*LIGHTS))
    for quality in range(82, 60, -2):
        im.save(OUT, quality=quality, subsampling=0, optimize=True, progressive=True)
        if os.path.getsize(OUT) <= MAX:
            break
    print(f"{OUT}: {os.path.getsize(OUT) / 1024:.0f} KB at quality {quality}")
