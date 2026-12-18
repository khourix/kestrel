"""Sentinel-1 from the Copernicus Data Space Ecosystem (CDSE), for the base watch's newest scenes.

Why: Planetary Computer's terrain-corrected copy reaches the base watch a median of about 20 hours after the pass, and
the base watch's own test passes only when a pass is known the day it is taken (docs/COPERNICUS_COUNTRY_PLAN.md,
COPERNICUS_COUNTRY.md). CDSE publishes Sentinel-1 GRD within about three hours, and its Sentinel Hub Process API returns
terrain-flattened gamma0, the same quantity as Planetary Computer's RTC.

Off unless WARWATCH_S1_SOURCE is "cdse" or "compare" and CDSE_CLIENT_ID and CDSE_CLIENT_SECRET are set (imagery.yml):

    pc       (default) Planetary Computer only, as before
    cdse     scenes Planetary Computer does not have yet are read from CDSE; everything else stays on Planetary Computer
    compare  as pc, and for up to basewatch.COMPARE_MAX site windows a run also read the scene from CDSE; both sources'
             metric go to history/basewatch_s1compare.csv with CDSE's delay and cost, and nothing else is taken from CDSE
             (docs/CDSE_S1_PLAN.md says what decides between pc and cdse)

A scene keeps one id whichever source read it (`scene_key`), so a scene read early from CDSE is not read again from
Planetary Computer. Needs numpy and rasterio, like imagery.py; the dashboard build never imports it.
"""
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
ODATA = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
PROCESS = "https://sh.dataspace.copernicus.eu/api/v1/process"
UA = {"User-Agent": "warwatch (github.com/khourix/warwatch)"}
EVALSCRIPT = """//VERSION=3
function setup() { return {input: [{bands: ["VV", "dataMask"]}], output: {bands: 2, sampleType: "FLOAT32"}}; }
function evaluatePixel(s) { return [s.VV, s.dataMask]; }
"""
_TOK = {"value": None, "until": 0.0}


def source():
    """'pc', 'cdse' or 'compare'; anything but pc needs both CDSE secrets, or it falls back to pc."""
    s = (os.environ.get("WARWATCH_S1_SOURCE") or "pc").strip().lower()
    if s not in ("cdse", "compare"):
        return "pc"
    return s if os.environ.get("CDSE_CLIENT_ID") and os.environ.get("CDSE_CLIENT_SECRET") else "pc"


def scene_key(name):
    """One id per Sentinel-1 scene, as Planetary Computer's RTC items are named:
    S1C_IW_GRDH_1SDV_<start>_<stop>_<orbit>_<datatake>_rtc. CDSE names carry a product code and .SAFE (and _COG) after the
    datatake; Planetary Computer ids already end in _rtc."""
    n = name.split("/")[-1]
    for suf in (".SAFE", ".safe"):
        if n.endswith(suf):
            n = n[: -len(suf)]
    if n.endswith("_rtc"):
        return n
    parts = n.split("_")
    if parts and parts[-1] == "COG":
        parts = parts[:-1]
    # S1C IW GRDH 1SDV start stop orbit datatake [code]
    return "_".join(parts[:8]) + "_rtc"


def _req(url, data=None, headers=None, form=False, timeout=120, meta=None):
    """The answer's body. With `meta` (a dict), the answer's headers go into meta["headers"], lower-cased."""
    hdr = dict(UA)
    hdr.update(headers or {})
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            hdr["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            hdr["Content-Type"] = "application/json"
    for wait in (0, 5, 20, 60):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=hdr), timeout=timeout) as r:
                if meta is not None:
                    meta["headers"] = {k.lower(): v for k, v in r.headers.items()}
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or wait == 60:
                raise
        except (urllib.error.URLError, TimeoutError):
            if wait == 60:
                raise
    raise RuntimeError("unreachable")


def token():
    if _TOK["value"] and _TOK["until"] - time.time() > 60:
        return _TOK["value"]
    r = json.loads(_req(TOKEN_URL, {"grant_type": "client_credentials", "client_id": os.environ["CDSE_CLIENT_ID"],
                                    "client_secret": os.environ["CDSE_CLIENT_SECRET"]}, form=True))
    _TOK.update(value=r["access_token"], until=time.time() + float(r.get("expires_in", 600)))
    return _TOK["value"]


def _attr(p, name):
    for a in p.get("Attributes", []):
        if a.get("Name") == name:
            return a.get("Value")
    return None


def odata_filter(bbox, start, end):
    lo0, la0, lo1, la1 = bbox
    poly = f"POLYGON(({lo0} {la0},{lo1} {la0},{lo1} {la1},{lo0} {la1},{lo0} {la0}))"
    return (f"Collection/Name eq 'SENTINEL-1' and contains(Name,'_IW_GRDH_1SDV_') "
            f"and OData.CSC.Intersects(area=geography'SRID=4326;{poly}') "
            f"and ContentDate/Start ge {start}T00:00:00.000Z and ContentDate/Start le {end}T23:59:59.999Z")


def item_of(p):
    """A CDSE OData product as the small STAC-like item imagery.orbit, imagery.day and basewatch read."""
    dirn = (_attr(p, "orbitDirection") or "?")[:1].upper()
    rel = _attr(p, "relativeOrbitNumber")
    t0, t1 = p["ContentDate"]["Start"], p["ContentDate"]["End"]
    return {"id": scene_key(p["Name"]), "_src": "cdse", "_name": p["Name"], "_t0": t0, "_t1": t1, "_published": p.get("PublicationDate"),
            "properties": {"datetime": t0, "sat:orbit_state": {"A": "ascending", "D": "descending"}.get(dirn, "?"),
                           "sat:relative_orbit": rel if rel is not None else "?"},
            "assets": {"vv": {"href": "cdse"}}}


def units(headers):
    """Processing units from a Sentinel Hub answer's headers (x-processingunits-spent), or None when it gives none."""
    for k, v in headers.items():
        if "processingunits" in k.lower():
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
    return None


def lag_hours(item):
    """Hours from the scene's start to CDSE's publication of it, or None when unknown."""
    try:
        t0 = dt.datetime.fromisoformat(item["_t0"].replace("Z", "+00:00"))
        t1 = dt.datetime.fromisoformat(item["_published"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, TypeError, ValueError):
        return None
    return round((t1 - t0).total_seconds() / 3600.0, 2)


def search(bbox, start, end):
    """Sentinel-1 IW GRDH dual-pol scenes over bbox between two ISO dates, one item per scene, oldest first."""
    q = urllib.parse.urlencode({"$filter": odata_filter(bbox, start, end), "$expand": "Attributes",
                                "$orderby": "ContentDate/Start asc", "$top": "200"})
    out = {}
    url = ODATA + "?" + q
    while url:
        page = json.loads(_req(url))
        for p in page.get("value", []):
            it = item_of(p)
            out.setdefault(it["id"], it)
        url = page.get("@odata.nextLink")
    return sorted(out.values(), key=lambda i: i["properties"]["datetime"])


def process_body(item, bbox, w, h):
    t0 = dt.datetime.fromisoformat(item["_t0"].replace("Z", "+00:00")) - dt.timedelta(seconds=1)
    t1 = dt.datetime.fromisoformat(item["_t1"].replace("Z", "+00:00")) + dt.timedelta(seconds=1)
    return {"input": {"bounds": {"bbox": list(bbox), "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
                      "data": [{"type": "sentinel-1-grd",
                                "dataFilter": {"timeRange": {"from": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "to": t1.strftime("%Y-%m-%dT%H:%M:%SZ")},
                                               "acquisitionMode": "IW", "polarization": "DV", "resolution": "HIGH"},
                                "processing": {"backCoeff": "GAMMA0_TERRAIN", "orthorectify": True, "demInstance": "COPERNICUS_30"}}]},
            "output": {"width": int(w), "height": int(h), "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
            "evalscript": EVALSCRIPT}


def read_vv(item, bbox, w, h, meta=None):
    """VV gamma0 (linear) on a w x h lon/lat grid over bbox, NaN outside the scene: the same array imagery.read returns for
    Planetary Computer's RTC 'vv' asset. With `meta`, meta["pu"] is the processing units Sentinel Hub says it spent."""
    import numpy as np
    from rasterio.io import MemoryFile
    got = {}
    raw = _req(PROCESS, process_body(item, bbox, w, h), headers={"Authorization": "Bearer " + token(), "Accept": "image/tiff"},
               timeout=180, meta=got)
    if meta is not None:
        meta["pu"] = units(got.get("headers", {}))
    with MemoryFile(raw) as mf, mf.open() as src:
        vv = src.read(1).astype("float64")
        ok = src.read(2) > 0
    vv[~ok] = np.nan
    return vv
