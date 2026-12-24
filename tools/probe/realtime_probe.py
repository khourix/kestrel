#!/usr/bin/env python3
"""One-off probe, second pass (24 December 2026): the facts the first pass left open. Reads public feeds once, prints derived facts,
stores nothing. Not part of the build: this branch is not for merging."""
import csv
import datetime as dt
import email.utils
import gzip
import io
import json
import os
import re
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "kestrel")
import config as C  # noqa: E402

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 kestrel-probe"


def get(url, timeout=40, data=None):
    h = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    if data is not None:
        h["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h), timeout=timeout) as r:
        b = r.read(60_000_000)
        return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b


def ago(t):
    return round((time.time() - t) / 60, 1)


def rss(url):
    t = get(url).decode("utf-8", "replace")
    items = re.split(r"<item[ >]|<entry[ >]", t)[1:]
    out = []
    for it in items:
        m = re.search(r"<(?:pubDate|dc:date|updated|published)>([^<]+)<", it)
        ti = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it, re.S)
        if not m:
            continue
        s = m.group(1).strip()
        try:
            v = email.utils.parsedate_to_datetime(s).timestamp()
        except Exception:
            try:
                v = dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
            except Exception:
                continue
        out.append((v, ti.group(1)[:70] if ti else ""))
    out.sort(reverse=True)
    hour = sum(1 for v, _ in out if time.time() - v < 3600)
    return f"{len(out)} items, {hour} in the last hour, newest {ago(out[0][0])} min ago: {out[0][1]}" if out else "no dated items"


def wiki():
    d = dt.datetime.now(dt.timezone.utc)
    t = get(f"https://dumps.wikimedia.org/other/pageviews/{d:%Y}/{d:%Y-%m}/").decode()
    rows = re.findall(r'pageviews-(\d{8}-\d{6})\.gz</a>\s+(\S+ \S+)\s+(\d+)', t)
    return f"now {d:%d %H:%M}; last files (hour, posted, bytes) {rows[-3:]}"


def ioda():
    n, out = int(time.time()), []
    for cc in ("IR", "UA", "LB"):
        d = json.loads(get(f"https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/{cc}?from={n - 14400}&until={n}"))
        for grp in d["data"]:
            for s in grp:
                v = [x for x in s["values"]]
                k = max((i for i, x in enumerate(v) if x is not None), default=None)
                out.append(f"{cc} {s['datasource']} step {s['step']}s newest value " + (f"{ago(s['from'] + k * s['step'])} min ago" if k is not None else "none"))
    return "; ".join(out)


def gdelt():
    out = []
    for f in ("lastupdate.txt", "lastupdate-translation.txt"):
        u = get("http://data.gdeltproject.org/gdeltv2/" + f).decode().split("\n")[0].split()
        stamp = re.search(r"(\d{14})", u[2]).group(1)
        t = dt.datetime.strptime(stamp, "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp()
        try:
            z = zipfile.ZipFile(io.BytesIO(get(u[2])))
            rows = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", "replace"), delimiter="\t"))
            mil = [r for r in rows if r[28] in ("18", "19", "20")]
            out.append(f"{f}: file stamped {ago(t)} min ago, {len(rows)} events, {len(mil)} assault/fight/mass violence, top places " + str(sorted({r[53] for r in mil if r[53]})[:25]))
        except Exception as e:
            out.append(f"{f}: file stamped {ago(t)} min ago, NOT downloadable: {e}")
    return " || ".join(out)


def prices():
    x = json.loads(get("https://api.hyperliquid.xyz/info", data={"type": "allMids", "dex": "xyz"}))
    want = {k: v for k, v in x.items() if any(s in k for s in ("OIL", "CL", "GOLD", "SILVER", "GAS", "BRENT", "EUR", "WHEAT", "DXY", "SP500", "ILS", "TTF"))}
    b = [t for t in json.loads(get("https://api.bitpin.ir/api/v1/mkt/tickers/")) if "USDT_IRT" in t["symbol"]]
    return f"{want} | bitpin {b}"


def adsb_quality():
    """Does adsb.lol's point search carry navigation accuracy (nac_p / nic), so jamming could be measured live?"""
    out = []
    for name, la, lo in (("Kaliningrad", 54.7, 20.5), ("Beirut", 33.9, 35.5), ("Hormuz", 26.6, 56.3), ("Istanbul", 41.0, 29.0), ("Taipei", 25.0, 121.5)):
        d = json.loads(get(f"https://api.adsb.lol/v2/point/{la}/{lo}/250"))
        ac = [a for a in d.get("ac", []) if a.get("alt_baro") != "ground"]
        q = [a for a in ac if a.get("nac_p") is not None and a.get("version", 0) >= 1]
        bad = [a for a in q if a["nac_p"] < 8]
        flag = sum(1 for a in ac if "gpsOkBefore" in a)
        out.append(f"{name}: {len(ac)} airborne, {len(q)} report accuracy, {len(bad)} below NACp 8, {flag} flagged gpsOkBefore")
        time.sleep(1.2)
    return "; ".join(out)


def adsb_poll():
    n, ok, sizes = 12, 0, set()
    for _ in range(n):
        try:
            ok += 1 if (d := json.loads(get("https://api.adsb.lol/v2/mil"))) else 0
            sizes.add(len(d["ac"]))
        except Exception as e:
            return f"stopped after {ok}: {e}"
        time.sleep(5)
    return f"{ok} of {n} reads at 5 s spacing answered; aircraft {sorted(sizes)}"


def opensky():
    d = json.loads(get("https://opensky-network.org/api/states/all"))
    s = [x for x in d["states"] if x[5] is not None and not x[8]]
    fresh = sum(1 for x in s if d["time"] - (x[3] or 0) <= 60)
    box = {}
    for t, b in C.BOXES.items():
        la0, la1, lo0, lo1 = b
        box[t] = sum(1 for x in s if la0 <= x[6] <= la1 and lo0 <= x[5] <= lo1)
    return f"{len(s)} airborne worldwide, {fresh} with a position under 60 s old; by theatre box {box}"


def goes():
    k = os.environ.get("FIRMS_MAP_KEY", "")
    out = []
    for name, box in (("Venezuela and Colombia", "-79,0,-59,13"), ("Middle East", "34,12,63,40")):
        t = get(f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{k}/GOES_NRT/{box}/1").decode()
        rows = list(csv.DictReader(io.StringIO(t)))
        ts = sorted({r["acq_date"] + " " + r["acq_time"].zfill(4) for r in rows if r.get("acq_date")})
        out.append(f"{name}: {len(rows)} rows, {len(ts)} times, last {ts[-3:]}")
    return "; ".join(out) + f"; now {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H%M}"


def lsa():
    t = get("https://datalsasaf.lsasvcs.ipma.pt/PRODUCTS/").decode("utf-8", "replace")
    return " ".join(re.findall(r'href="([^"]+)"', t))[:600]


def usgs():
    d = json.loads(get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson"))
    return f"generated {ago(d['metadata']['generated'] / 1000)} min ago, newest quake {ago(max(f['properties']['time'] for f in d['features']) / 1000)} min ago"


def emsc():
    d = json.loads(get("https://www.seismicportal.eu/fdsnws/event/1/query?limit=60&format=json"))["features"]
    lag = sorted((dt.datetime.fromisoformat(f["properties"]["lastupdate"].replace("Z", "+00:00")) - dt.datetime.fromisoformat(f["properties"]["time"].replace("Z", "+00:00"))).total_seconds() / 60 for f in d)
    newest = max(dt.datetime.fromisoformat(f["properties"]["time"].replace("Z", "+00:00")).timestamp() for f in d)
    return f"newest quake {ago(newest)} min ago; last update after the quake, median {lag[len(lag) // 2]:.0f} min"


F = {"wikimedia": wiki, "ioda": ioda, "gdelt": gdelt, "prices": prices, "adsb quality": adsb_quality, "adsb poll": adsb_poll, "opensky": opensky, "goes": goes, "lsa": lsa,
     "usgs": usgs, "emsc": emsc}
R = {"google news 1h": "https://news.google.com/rss/search?q=(missile%20OR%20airstrike%20OR%20drone%20attack)%20when%3A1h&hl=en-US&gl=US&ceid=US:en"}
R.update({"bbc": "https://feeds.bbci.co.uk/news/world/rss.xml", "france24": "https://www.france24.com/en/rss", "dw": "https://rss.dw.com/rdf/rss-en-world", "guardian": "https://www.theguardian.com/world/rss",
          "aljazeera": "https://www.aljazeera.com/xml/rss/all.xml", "kyivindependent": "https://kyivindependent.com/news-archive/rss/", "ukrinform": "https://www.ukrinform.net/rss/block-lastnews",
          "jpost": "https://www.jpost.com/rss/rssfeedsfrontpage.aspx", "irna": "https://en.irna.ir/rss", "mehr": "https://en.mehrnews.com/rss", "yonhap": "https://en.yna.co.kr/RSS/news.xml",
          "focustaiwan": "https://feeds.feedburner.com/rsscna/engnews", "dawn": "https://www.dawn.com/feeds/home", "scmp": "https://www.scmp.com/rss/91/feed", "mee": "https://www.middleeasteye.net/rss",
          "centcom": "https://www.centcom.mil/DesktopModules/ArticleCS/RSS.ashx?ContentType=2&Site=808&max=20", "contracts": "https://www.war.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=400&Site=945&max=10",
          "reliefweb": "https://reliefweb.int/updates/rss.xml", "fcdo": "https://www.gov.uk/foreign-travel-advice.atom", "state": "https://travel.state.gov/_res/rss/TAsTWs.xml",
          "embassy il": "https://il.usembassy.gov/category/alert/feed/", "embassy iq": "https://iq.usembassy.gov/category/alert/feed/", "embassy lb": "https://lb.usembassy.gov/category/alert/feed/",
          "embassy ve": "https://ve.usembassy.gov/category/alert/feed/", "embassy tw": "https://www.ait.org.tw/category/alert/feed/", "embassy pk": "https://pk.usembassy.gov/category/alert/feed/",
          "netblocks": "https://mastodon.social/@netblocks.rss"})


def run(item):
    name, fn = item
    try:
        return f"FACT|{name}|{fn() if callable(fn) else rss(fn)}"
    except Exception as e:
        return f"NOFACT|{name}|{type(e).__name__}: {str(e)[:160]}"


if __name__ == "__main__":
    with ThreadPoolExecutor(12) as ex:
        for x in ex.map(run, list(F.items()) + list(R.items())):
            print(x[:1500], flush=True)
