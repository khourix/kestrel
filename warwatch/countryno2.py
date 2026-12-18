#!/usr/bin/env python3
"""Nitrogen dioxide per country, daily, from Sentinel-5P (December 2026; docs/PER_COUNTRY.md, phase 4).

Why: NO2 comes from burning fuel, in power plants, refineries, factories and traffic. A country whose plants and refineries
are struck, or whose cities empty or go dark, shows a fall; a lockdown did in 2020. It reads through the news blackout and
needs no receiver on the ground.

What: TROPOMI on Sentinel-5P measures the tropospheric NO2 column every day over the whole world (about 5.5 km by 3.5 km
pixels; mol/m2). The Copernicus Data Space Ecosystem's Sentinel Hub (CDSE_CLIENT_ID, CDSE_CLIENT_SECRET, the same client
the imagery job uses; warwatch/cdse.py) returns one day as one picture: the world from 60 S to 75 N on a GRID-degree grid,
each cell the most recent pixel of the day whose quality is 75 or more (Sentinel Hub's default for NO2), as a 16-bit PNG
(0 no data, else round((micromol/m2 + OFFSET) * SCALE)). A request costs about 2 of the free tier's 10,000 processing units a
month, which the imagery job shares, so a run makes at most BUDGET requests.

Each cell goes to the country its centre lies in, by the same map and rule the other signals use (cells(): a small island
country with no cell centre on land has no value). A country's day is the mean of its
cells with data, in micromol/m2, given when at least MIN_COVER of its cells had data (cloud hides the ground), and the share
of its cells with data. history/country/backfill/no2/<year>.csv, written by this job only.

A run reads yesterday first if it is not in the record, then goes back to FIRST, newest first. A recent day with no data at
all is not posted yet and is asked again later; an older one is marked missing (day,-). A day is a reading: a country with
no value that day has none, never a zero.

    python3 warwatch/countryno2.py [--budget N]       # country-rotate.yml
"""
import argparse
import datetime as dt
import os
import struct
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import countrysignals as CS  # noqa: E402

PROCESS = "https://sh.dataspace.copernicus.eu/api/v1/process"
FIRST = "2024-01-01"      # how far back the record goes, as IODA's
BUDGET = 12               # requests a run (about 24 processing units); two runs a day reach FIRST in about a month
PAUSE = 2.0               # seconds between requests
GRID = 0.25               # degrees a cell
NORTH, SOUTH = 75.0, -60.0
WIDTH, HEIGHT = int(360 / GRID), int((NORTH - SOUTH) / GRID)
OFFSET, SCALE = 100.0, 50.0   # value = (micromol/m2 + OFFSET) * SCALE: -100 to about 1,210 micromol/m2 in steps of 0.02
MIN_COVER = 0.2           # share of a country's cells with data for its day to be given
RECENT = 3                # a day this recent with no data at all is not posted yet: it is asked again on a later run
EVALSCRIPT = f"""//VERSION=3
function setup() {{ return {{input: [{{bands: ["NO2", "dataMask"]}}], output: {{bands: 1, sampleType: "UINT16"}}}}; }}
function evaluatePixel(s) {{
  if (s.dataMask == 0) return [0];
  return [Math.max(1, Math.min(65535, Math.round((s.NO2 * 1e6 + {OFFSET}) * {SCALE})))];
}}
"""


def body(day):
    """The Process API request for one day of the world."""
    return {"input": {"bounds": {"bbox": [-180, SOUTH, 180, NORTH], "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
                      "data": [{"type": "sentinel-5p-l2",
                                "dataFilter": {"timeRange": {"from": day + "T00:00:00Z", "to": day + "T23:59:59Z"},
                                               "mosaickingOrder": "mostRecent"},
                                "processing": {"minQa": 75}}]},
            "output": {"width": WIDTH, "height": HEIGHT, "responses": [{"identifier": "default", "format": {"type": "image/png"}}]},
            "evalscript": EVALSCRIPT}


def png_gray16(data):
    """A 16-bit greyscale PNG, as Sentinel Hub writes a one-band UINT16 answer -> (width, height, [row of ints, ...])."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG: " + data[:120].decode("utf-8", "replace"))
    pos, idat, w, h = 8, [], 0, 0
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if (depth, colour, interlace) != (16, 0, 0):
                raise ValueError(f"PNG of depth {depth}, colour type {colour}, interlace {interlace}; want 16-bit grey")
        elif kind == b"IDAT":
            idat.append(chunk)
        elif kind == b"IEND":
            break
    raw, bpp, stride = zlib.decompress(b"".join(idat)), 2, 2 * w
    prev, out, i = bytearray(stride), [], 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                line[x] = (line[x] + ((line[x - bpp] if x >= bpp else 0) + prev[x]) // 2) & 255
        elif f == 4:
            for x in range(stride):
                a, b, c = (line[x - bpp] if x >= bpp else 0), prev[x], (prev[x - bpp] if x >= bpp else 0)
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out.append(struct.unpack(f">{w}H", bytes(line)))
        prev = line
    return w, h, out


def cells(rows, rings, grid=GRID, north=NORTH, south=SOUTH):
    """{iso2: [(row, col), ...]}: the grid cells whose centre lies inside each country's outline, by the rule
    countrydata.country_at uses for a point (inside the table's box padded by half a degree, then an odd number of outline
    edges to its east), done a grid row at a time. A cell two countries claim goes to the first in the table, as there."""
    import bisect
    nrow, ncol = int(round((north - south) / grid)), int(round(360 / grid))
    taken, out = set(), {}
    for r in rows:
        iso = r["iso2"]
        if iso not in rings or not r.get("lat_min"):
            continue
        la0, la1, lo0, lo1 = (float(r[k]) for k in ("lat_min", "lat_max", "lon_min", "lon_max"))
        edges = [(x0, y0, x1, y1) for ring in rings[iso] for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]) if y0 != y1]
        r0 = max(0, int((north - (la1 + 0.5)) / grid))
        r1 = min(nrow - 1, int((north - (la0 - 0.5)) / grid))
        c0 = max(0, int((lo0 - 0.5 + 180) / grid))
        c1 = min(ncol - 1, int((lo1 + 0.5 + 180) / grid))
        mine = []
        for row in range(r0, r1 + 1):
            lat = north - (row + 0.5) * grid
            if not la0 - 0.5 <= lat <= la1 + 0.5:
                continue
            xs = sorted(x0 + (lat - y0) * (x1 - x0) / (y1 - y0) for x0, y0, x1, y1 in edges if (y0 > lat) != (y1 > lat))
            if not xs:
                continue
            for col in range(c0, c1 + 1):
                lon = -180 + (col + 0.5) * grid
                if lo0 - 0.5 <= lon <= lo1 + 0.5 and (len(xs) - bisect.bisect_right(xs, lon)) % 2 and (row, col) not in taken:
                    taken.add((row, col))
                    mine.append((row, col))
        if mine:
            out[iso] = mine
    return out


def means(grid_rows, by_country, min_cover=MIN_COVER):
    """One day's grid -> ({iso2: mean micromol/m2}, {iso2: share of cells with data}); the mean only where the share is at
    least min_cover."""
    no2, cover = {}, {}
    for iso, cs in by_country.items():
        vals = [grid_rows[r][c] for r, c in cs if grid_rows[r][c]]
        cover[iso] = round(len(vals) / len(cs), 3)
        if vals and cover[iso] >= min_cover:
            no2[iso] = round(sum(v / SCALE - OFFSET for v in vals) / len(vals), 2)
    return no2, cover


def todo(done, yesterday, first=FIRST):
    """Days to read, newest first: yesterday back to `first`, less the days the record has (read or missing)."""
    out, d = [], dt.date.fromisoformat(yesterday)
    stop = dt.date.fromisoformat(first)
    while d >= stop:
        if d.isoformat() not in done:
            out.append(d.isoformat())
        d -= dt.timedelta(days=1)
    return out


def run(rows, rings, fetch=None, now=None, base=None, budget=BUDGET, pause=PAUSE):
    """Read up to `budget` days into the record. fetch(day) -> PNG bytes. -> (days written, requests)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    base = base or CS.root()
    if fetch is None:
        import cdse
        fetch = lambda day: cdse._req(PROCESS, body(day), headers={"Authorization": "Bearer " + cdse.token(), "Accept": "image/png"},
                                      timeout=180)
    yesterday = (now.date() - dt.timedelta(days=1)).isoformat()
    recent = (now.date() - dt.timedelta(days=RECENT)).isoformat()
    days = todo(CS.backfilled(base, "no2"), yesterday)[:budget]
    if not days:
        return [], 0
    t0 = time.monotonic()
    by_country = cells(rows, rings)
    print(f"no2: {sum(len(v) for v in by_country.values())} land cells in {len(by_country)} countries "
          f"({time.monotonic() - t0:.0f} s)", flush=True)
    written, asked, fails = [], 0, 0
    for day in days:
        asked += 1
        try:
            w, h, grid = png_gray16(fetch(day))
            if (w, h) != (WIDTH, HEIGHT):
                raise ValueError(f"answer is {w} x {h}, not {WIDTH} x {HEIGHT}")
        except Exception as e:
            fails += 1
            print(f"no2: {day} failed: {str(e)[:200]}", flush=True)
            if fails >= 3:
                print("no2: three requests failed; stopping this run", flush=True)
                break
            time.sleep(pause)
            continue
        no2, cover = means(grid, by_country)
        if not any(cover.values()):
            if day >= recent:
                print(f"no2: {day} has no data yet; asked again on a later run", flush=True)
            else:
                CS.append_backfill(base, "no2", day, {}, missing=True)
                print(f"no2: {day} has no data; marked missing", flush=True)
            time.sleep(pause)
            continue
        CS.append_backfill(base, "no2", day, {"no2": no2, "no2_cover": cover})
        written.append(day)
        print(f"no2: {day} written, {len(no2)} countries with a value", flush=True)
        time.sleep(pause)
    return written, asked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=BUDGET)
    a = ap.parse_args()
    if not (os.environ.get("CDSE_CLIENT_ID") and os.environ.get("CDSE_CLIENT_SECRET")):
        print("no2: CDSE_CLIENT_ID and CDSE_CLIENT_SECRET are not set; skipped", flush=True)
        return
    import countries as K
    import countrydata as D
    import geo
    rows = K.load()
    written, asked = run(rows, D.shapes(geo.load(), rows), budget=a.budget)
    print(f"no2: {len(written)} days written in {asked} requests", flush=True)


if __name__ == "__main__":
    main()
