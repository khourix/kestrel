#!/usr/bin/env python3
"""One-off: small real samples of the live feeds, for the collector's parser tests. Reads only; prints no key. Removed after its run."""
import base64
import concurrent.futures
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "kestrel"))
UA = {"User-Agent": "Mozilla/5.0 (compatible; kestrel-live/1.0)"}
NOW = dt.datetime.now(dt.timezone.utc)


def get(url, headers=None, data=None, timeout=60, raw=False):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=dict(UA, **(headers or {})), data=data), timeout=timeout)
    b = r.read()
    if b[:2] == b"\x1f\x8b" and not raw:
        b = gzip.decompress(b)
    return b, dict(r.headers)


def show(name, body, note=""):
    if not isinstance(body, bytes):
        body = (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode()
    text = base64.b64encode(gzip.compress(body, 9)).decode()
    out = [f"NOTE {name} {len(body)} bytes {note}"]
    out += [f"SAMPLE {name} {i // 6000} {text[i:i + 6000]}" for i in range(0, len(text), 6000)]
    return "\n".join(out)


def rss(b, n=3):
    t = b.decode("utf-8", "replace")
    parts = re.split(r"(?=<item[ >]|<entry[ >])", t)
    end = "</channel></rss>" if "<rss" in t else "</rdf:RDF>" if "<rdf" in t.lower() else "</feed>"
    items = [re.sub(r"<(content:encoded|description|summary|content)\b.*?</\1>", "", p, flags=re.S)[:1800] for p in parts[1:n + 1]]
    return parts[0][:1500] + "".join(items) + end, len(parts) - 1


def mil():
    b, _ = get("https://api.adsb.lol/v2/mil")
    j = json.loads(b); ac = j["ac"]; n = len(ac)
    j["ac"] = ac[:4] + [a for a in ac if a.get("alt_baro") == "ground"][:1] + [a for a in ac if a.get("lat") is None][:1]
    return show("mil", j, f"{n} aircraft")


def milfi():
    b, _ = get("https://opendata.adsb.fi/api/v2/mil")
    j = json.loads(b); ac = j["ac"]; n = len(ac); j["ac"] = ac[:2]
    return show("mil_fi", j, f"{n} aircraft")


def hub():
    b, _ = get("https://api.adsb.lol/v2/point/54.7/20.5/250")
    j = json.loads(b); ac = j["ac"]; n = len(ac); j["ac"] = [a for a in ac if (a.get("nac_p") or 9) < 8][:2] + [a for a in ac if (a.get("nac_p") or 0) >= 8][:2]
    return show("hub", j, f"{n} aircraft")


def tzeva():
    b, _ = get("https://api.tzevaadom.co.il/alerts-history")
    j = json.loads(b)
    c, h = get("https://www.tzevaadom.co.il/static/cities.json?v=5")
    v, _ = get("https://api.tzevaadom.co.il/lists-versions")
    n, _ = get("https://api.tzevaadom.co.il/notifications")
    return "\n".join([show("tzeva_history", j[:6], f"{len(j)} groups"), show("tzeva_cities", c, h.get("Content-Type", "")), show("tzeva_versions", v), show("tzeva_now", n)])


def ukraine():
    b, _ = get("https://api.alerts.in.ua/v1/alerts/active.json", {"Authorization": "Bearer " + os.environ["ALERTS_IN_UA_TOKEN"]})
    return show("ua", b)


def goes():
    k = os.environ["FIRMS_MAP_KEY"]
    out = []
    for name, box in (("goes_me", "34,12,63,40"), ("goes_ua", "22,44,41,53")):
        b, _ = get(f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{k}/GOES_NRT/{box}/1", timeout=120)
        rows = b.decode().splitlines()
        out.append(show(name, "\n".join(rows[:1] + rows[-1500:]), f"{len(rows) - 1} rows, sats {sorted({r.split(',')[7] for r in rows[1:] if len(r.split(',')) > 7})}"))
    return "\n".join(out)


def ioda():
    t = int(time.time()); out = []
    for cc in ("IR", "UA"):
        b, _ = get(f"https://api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/{cc}?from={t - 6 * 3600}&until={t}")
        out.append(show(f"ioda_{cc}", b))
    b, _ = get(f"https://api.ioda.inetintel.cc.gatech.edu/v2/outages/alerts?entityType=country&from={t - 24 * 3600}&until={t}&limit=200")
    out.append(show("ioda_alerts", b[:60000]))
    return "\n".join(out)


def gdelt():
    out = []
    for name in ("lastupdate", "lastupdate-translation"):
        b, _ = get(f"http://data.gdeltproject.org/gdeltv2/{name}.txt")
        out.append(show(f"gdelt_{name}", b))
        url = b.decode().split()[2]
        for _ in range(4):
            try:
                z, h = get(url, raw=True); break
            except Exception as e:
                out.append(f"NOTE gdelt zip {e}"); time.sleep(20)
        else:
            continue
        rows = zipfile.ZipFile(io.BytesIO(z)).read(zipfile.ZipFile(io.BytesIO(z)).namelist()[0]).decode("utf-8", "replace").splitlines()
        keep = [r for r in rows if r.split("\t")[28] in ("18", "19", "20")][:12] + rows[:4]
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as f:
            f.writestr("20261224.export.CSV", "\n".join(keep))
        out.append(show(f"gdelt_zip_{name}", buf.getvalue(), f"{len(rows)} events, {len(z)} zip bytes"))
    return "\n".join(out)


def quakes():
    b, _ = get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson")
    j = json.loads(b); n = len(j["features"]); j["features"] = j["features"][:4]
    e, _ = get("https://www.seismicportal.eu/fdsnws/event/1/query?limit=3&format=json")
    g, _ = get("https://www.gdacs.org/gdacsapi/api/events/geteventlist/EVENTS4APP")
    gj = json.loads(g); gn = len(gj["features"]); gj["features"] = gj["features"][:4]
    return "\n".join([show("usgs", j, f"{n}"), show("emsc", e), show("gdacs", gj, f"{gn}")])


def opensky():
    t = json.loads(get("https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token",
                       data=urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": os.environ["OPENSKY_CLIENT_ID"],
                                                    "client_secret": os.environ["OPENSKY_CLIENT_SECRET"]}).encode())[0])
    b, h = get("https://opensky-network.org/api/states/all", {"Authorization": "Bearer " + t["access_token"]})
    j = json.loads(b); n = len(j["states"]); j["states"] = j["states"][:6]
    return show("opensky", j, f"{n} states, token for {t.get('expires_in')} s, credits left {h.get('X-Rate-Limit-Remaining')}, {len(b)} bytes")


def notam():
    import sources as S
    host, tok = S.nms_token(os.environ["FAA_CLIENT_ID"], os.environ["FAA_CLIENT_SECRET"])
    out = []
    for q in ({"lastUpdatedDate": (NOW - dt.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")},
              {"lastUpdatedDate": (NOW - dt.timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"), "classification": "INTERNATIONAL"}):
        try:
            b, h = get(host + "/nmsapi/v1/notams?" + urllib.parse.urlencode(q), {"Authorization": "Bearer " + tok, "nmsResponseFormat": "GEOJSON"}, timeout=120)
            j = json.loads(b); d = j.get("data") or {}; k = next((x for x in d if isinstance(d[x], list)), None)
            n = len(d[k]) if k else -1
            if k:
                d[k] = d[k][:3]
            out.append(show("notam_" + str(len(q)), j, f"{n} notices, {len(b)} bytes, keys {list(d)}, headers {[x for x in h if 'limit' in x.lower() or 'retry' in x.lower()]}"))
        except urllib.error.HTTPError as e:
            out.append(f"NOTE notam {q.keys()} HTTP {e.code} {e.read()[:300]}")
    return "\n".join(out)


FEEDS = {"embassy_il": "https://il.usembassy.gov/category/alert/feed/", "embassy_ir": "https://ir.usembassy.gov/category/alert/feed/", "embassy_iq": "https://iq.usembassy.gov/category/alert/feed/",
         "embassy_kr": "https://kr.usembassy.gov/category/alert/feed/", "embassy_ye": "https://ye.usembassy.gov/category/alert/feed/", "embassy_sa": "https://sa.usembassy.gov/category/alert/feed/",
         "embassy_ae": "https://ae.usembassy.gov/category/alert/feed/", "embassy_jo": "https://jo.usembassy.gov/category/alert/feed/", "embassy_eg": "https://eg.usembassy.gov/category/alert/feed/",
         "embassy_kw": "https://kw.usembassy.gov/category/alert/feed/", "embassy_bh": "https://bh.usembassy.gov/category/alert/feed/", "embassy_sd": "https://sd.usembassy.gov/category/alert/feed/",
         "embassy_ly": "https://ly.usembassy.gov/category/alert/feed/", "embassy_cd": "https://cd.usembassy.gov/category/alert/feed/", "embassy_in": "https://in.usembassy.gov/category/alert/feed/",
         "embassy_pl": "https://pl.usembassy.gov/category/alert/feed/", "embassy_ru": "https://ru.usembassy.gov/category/alert/feed/", "embassy_ait": "https://www.ait.org.tw/category/alert/feed/",
         "news_bbc": "https://feeds.bbci.co.uk/news/world/rss.xml", "news_aj": "https://www.aljazeera.com/xml/rss/all.xml", "news_dw": "https://rss.dw.com/rdf/rss-en-world",
         "news_guardian": "https://www.theguardian.com/world/rss", "news_nyt": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "news_kyiv": "https://kyivindependent.com/news-archive/rss/",
         "news_ukrinform": "https://www.ukrinform.net/rss/block-lastnews", "news_interfax": "https://en.interfax.com.ua/news/last.rss", "news_jpost": "https://www.jpost.com/rss/rssfeedsheadlines.aspx",
         "news_irna": "https://en.irna.ir/rss", "news_mehr": "https://en.mehrnews.com/rss", "news_yonhap": "https://en.yna.co.kr/RSS/news.xml", "news_focus": "https://feeds.feedburner.com/rsscna/engnews",
         "news_dawn": "https://www.dawn.com/feeds/home", "news_anadolu": "https://www.aa.com.tr/en/rss/default?cat=world", "news_rferl": "https://www.rferl.org/api/", "news_xinhua": "http://www.xinhuanet.com/english/rss/worldrss.xml",
         "news_scmp": "https://www.scmp.com/rss/91/feed", "news_mee": "https://www.middleeasteye.net/rss", "news_libya": "https://libyaherald.com/feed/", "news_usni": "https://news.usni.org/feed",
         "reliefweb": "https://reliefweb.int/updates/rss.xml", "netblocks": "https://mastodon.social/@netblocks.rss",
         "gnews": "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": "(Iran OR Tehran) (missile OR strike OR attack) when:1h", "hl": "en-US", "gl": "US", "ceid": "US:en"})}


def feed(name):
    b, h = get(FEEDS[name], timeout=40)
    text, n = rss(b)
    return show(name, text, f"{n} items, {len(b)} bytes, {h.get('Content-Type')}")


def rest():
    out = []
    b, _ = get("https://api.hyperliquid.xyz/info", {"Content-Type": "application/json"}, b'{"type":"metaAndAssetCtxs","dex":"xyz"}')
    out.append(show("hyper_ctx", b))
    b, _ = get("https://api.hyperliquid.xyz/info", {"Content-Type": "application/json"}, b'{"type":"allMids","dex":"xyz"}')
    out.append(show("hyper_mids", b))
    b, _ = get("https://api.bitpin.ir/api/v1/mkt/tickers/")
    j = json.loads(b); rows = j if isinstance(j, list) else j.get("results") or []
    out.append(show("rial", [r for r in rows if "USDT_IRT" in json.dumps(r)][:2] + rows[:1]))
    b, _ = get("https://services.swpc.noaa.gov/json/planetary_k_index_1m.json")
    out.append(show("kp", json.loads(b)[-5:]))
    b, _ = get("https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=3&mode=list")
    out.append(show("launches", b))
    b, _ = get("https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode({"q": "Iran", "limit_per_type": 2}))
    out.append(show("poly", b[:80000]))
    return "\n".join(out)


def ships():
    """aisstream with a list of ships in place of whole seas: how many messages, and does a second connection beside ais.yml work?"""
    import asyncio
    import importlib
    try:
        ws = importlib.import_module("websockets")
    except ImportError:
        return "NOTE ships no websockets module"
    st = json.loads(get("https://raw.githubusercontent.com/khourix/kestrel/ais/state.json")[0])
    pick = sorted(((s.get("ts", 0), mm) for mm, s in st["ships"].items() if int(s.get("t") or 0) in (35, 55)), reverse=True)[:50]

    async def go():
        got, first = {}, []
        async with ws.connect("wss://stream.aisstream.io/v0/stream", open_timeout=20) as w:
            await w.send(json.dumps({"APIKey": os.environ["AISSTREAM_API_KEY"], "BoundingBoxes": [[[-90, -180], [90, 180]]],
                                     "FiltersShipMMSI": [m for _, m in pick], "FilterMessageTypes": ["PositionReport", "ShipStaticData", "StandardClassBPositionReport"]}))
            end = time.time() + 60
            while time.time() < end:
                try:
                    m = json.loads(await asyncio.wait_for(w.recv(), 10))
                except asyncio.TimeoutError:
                    continue
                k = m.get("MessageType") or "error"
                got[k] = got.get(k, 0) + 1
                if got[k] <= 2:
                    first.append(m)
        return got, first
    got, first = asyncio.run(go())
    return show("ships", first, f"{len(pick)} ships asked, in 60 s: {got}")


def sockets():
    import asyncio
    import websockets

    async def listen(url, secs, **kw):
        out = []
        async with websockets.connect(url, open_timeout=20, **kw) as w:
            end = time.time() + secs
            while time.time() < end and len(out) < 3:
                try:
                    out.append(json.loads(await asyncio.wait_for(w.recv(), max(1, end - time.time()))))
                except asyncio.TimeoutError:
                    break
        return out
    a = asyncio.run(listen("wss://ws.tzevaadom.co.il/socket?platform=WEB", 60, origin="https://www.tzevaadom.co.il", user_agent_header=UA["User-Agent"]))
    b = asyncio.run(listen("wss://www.seismicportal.eu/standing_order/websocket", 90))
    return show("ws_tzeva", a, f"{len(a)}") + "\n" + show("ws_emsc", b, f"{len(b)}")


JOBS = [(f.__name__, f) for f in (mil, milfi, hub, tzeva, ukraine, goes, ioda, gdelt, quakes, opensky, notam, rest, ships, sockets)] + [(n, lambda n=n: feed(n)) for n in FEEDS]


def one(job):
    try:
        return job[1]()
    except Exception as e:
        return f"NOTE {job[0]} FAILED {type(e).__name__} {str(e)[:160]}"


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        for text in pool.map(one, JOBS):
            print(text, flush=True)
