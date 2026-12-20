#!/usr/bin/env python3
"""The sea lanes' shapes, warwatch/data/lanes.geojson (KESTREL_SPEC.md section 6.5; TRIPWIRES_BY_PLACE_PLAN.md, "Lane shapes").
Run once by hand; its output is committed and the build only reads it.

    python3 tools/lanes-build.py --marine ne_10m_geography_marine_polys.geojson

The marine polygons are Natural Earth's 10 m "geography marine polys" (public domain), downloaded by hand from
https://github.com/nvkelso/natural-earth-vector (geojson/). Each sea in theatres.json takes its Natural Earth polygon (the
Baltic with the gulfs of Bothnia, Finland and Riga, which Natural Earth draws apart), clipped to 200 nautical miles from the
lane's listed shores (the app's own country shapes), and simplified to 0.05 degrees. Each chokepoint keeps its box from
theatres.json as it is. It prints each lane's area so the PR can show them.

Needs shapely (pip install shapely); the build never runs it.
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))

import countries as K  # noqa: E402
import geo  # noqa: E402

OUT = os.path.join(ROOT, "warwatch", "data", "lanes.geojson")
NM200_KM = 200 * 1.852
SIMPLIFY = 0.05
NE_NAMES = {"persian_gulf": ["Persian Gulf"], "gulf_of_oman": ["Gulf of Oman"], "arabian_sea": ["Arabian Sea"],
            "red_sea": ["Red Sea"], "gulf_of_aden": ["Gulf of Aden"], "black_sea": ["Black Sea"],
            "baltic_sea": ["Baltic Sea", "Gulf of Bothnia", "Gulf of Finland", "Gulf of Riga"],
            "south_china_sea": ["South China Sea"], "caribbean": ["Caribbean Sea"]}


def _proj(lat0):
    """A local equirectangular plane in km around latitude lat0, and back: good to a few per cent over one sea."""
    kx, ky = 111.32 * math.cos(math.radians(lat0)), 110.57
    return (lambda x, y, z=None: (x * kx, y * ky)), (lambda x, y, z=None: (x / kx, y / ky))


def main(argv=None):
    from shapely.geometry import box, mapping, shape, Polygon, MultiPolygon
    from shapely.ops import transform, unary_union
    ap = argparse.ArgumentParser()
    ap.add_argument("--marine", required=True)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    with open(os.path.join(ROOT, "warwatch", "data", "theatres.json")) as f:
        lanes = json.load(f)["lanes"]
    with open(a.marine) as f:
        marine = json.load(f)["features"]
    rows = K.load()
    by_name = {r["map_name"]: r["iso3"] for r in rows if r["map_name"]}
    land = {}
    for _, name, rings in geo.countries(geo.load()):
        if name in by_name:
            polys = [Polygon(r) for r in rings if len(r) >= 4]
            land.setdefault(by_name[name], []).extend(p.buffer(0) for p in polys)
    feats = []
    for lid, ln in lanes.items():
        if ln.get("box"):
            la0, la1, lo0, lo1 = ln["box"]
            g, kind = box(lo0, la0, lo1, la1), "chokepoint"
        else:
            parts = [shape(f["geometry"]) for f in marine if f["properties"].get("name") in NE_NAMES[lid]]
            if not parts:
                sys.exit(f"{lid}: no Natural Earth polygon named {NE_NAMES[lid]}")
            sea = unary_union(parts)
            fwd, back = _proj(sea.centroid.y)
            shores = unary_union([p for c in ln["shores"] for p in land.get(c, [])])
            reach = transform(back, transform(fwd, shores).buffer(NM200_KM, resolution=8))
            g, kind = sea.intersection(reach).simplify(SIMPLIFY, preserve_topology=True), "sea"
        if isinstance(g, Polygon):
            g = MultiPolygon([g])
        fwd, _ = _proj(g.centroid.y)
        area = transform(fwd, g).area
        print(f"{lid:16s} {kind:10s} {area:12,.0f} km2")
        geom = json.loads(json.dumps(mapping(g)), parse_float=lambda x: round(float(x), 3))
        feats.append({"type": "Feature", "id": lid, "properties": {"id": lid, "name": ln["name"], "kind": kind, "km2": round(area)},
                      "geometry": geom})
    with open(a.out, "w") as f:
        json.dump({"type": "FeatureCollection", "features": feats}, f, separators=(",", ":"))
        f.write("\n")
    print(f"{len(feats)} lanes -> {os.path.relpath(a.out, ROOT)} ({os.path.getsize(a.out):,} bytes)")


if __name__ == "__main__":
    main()
