#!/usr/bin/env python3
"""One-off probe for the near-real-time proposal (24 December 2026): can a GitHub runner read each candidate feed, how old is its
newest item, how big is it, and does it let a browser read it directly (CORS)? Public feeds only. Prints one line a source; writes nothing.
Not part of the build: this branch is not for merging."""
import datetime as dt
import email.utils
import gzip
import json
import os
import re
import sys
import time
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 kestrel-probe"
NOW = time.time()
H = "https://"
TG = ["kpszsu", "war_monitor", "idfofficial", "rybar", "DeepStateUA", "CENTCOM", "AbuAliEnglish", "ClashReport", "sepah_pasdaran", "QudsNen",
      "englishabuali", "liveukraine_media", "tasnimnews_en", "PressTV", "mod_russia_en", "UkraineNow"]
RSS = {"bbc_world": H + "feeds.bbci.co.uk/news/world/rss.xml", "aljazeera": H + "www.aljazeera.com/xml/rss/all.xml",
       "france24": H + "www.france24.com/en/rss", "dw": "https://rss.dw.com/rdf/rss-en-world", "guardian_world": H + "www.theguardian.com/world/rss",
       "nyt_world": H + "rss.nytimes.com/services/xml/rss/nyt/World.xml", "tass": H + "tass.com/rss/v2.xml",
       "kyivindependent": H + "kyivindependent.com/news-archive/rss/", "ukrinform": H + "www.ukrinform.net/rss/block-lastnews",
       "interfax_ua": H + "en.interfax.com.ua/news/last.rss", "timesofisrael": H + "www.timesofisrael.com/feed/", "jpost": H + "www.jpost.com/rss/rssfeedsfrontpage.aspx",
       "irna": H + "en.irna.ir/rss", "tasnim": H + "www.tasnimnews.com/en/rss/feed/0/8/0/most-visited", "mehr": H + "en.mehrnews.com/rss",
       "yonhap": H + "en.yna.co.kr/RSS/news.xml", "focustaiwan": H + "feeds.feedburner.com/rsscna/engnews", "dawn": H + "www.dawn.com/feeds/home",
       "anadolu": H + "www.aa.com.tr/en/rss/default?cat=world", "rferl": H + "www.rferl.org/api/zrqiteuuir", "sudantribune": H + "sudantribune.com/feed/",
       "xinhua": "http://www.xinhuanet.com/english/rss/worldrss.xml", "scmp": H + "www.scmp.com/rss/91/feed", "alarabiya": H + "english.alarabiya.net/feed/rss2/en.xml",
       "middleeasteye": H + "www.middleeasteye.net/rss", "rudaw": H + "www.rudaw.net/english/rss", "libyaherald": H + "libyaherald.com/feed/",
       "centcom_pr": H + "www.centcom.mil/DesktopModules/ArticleCS/RSS.ashx?ContentType=2&Site=808&max=20",
       "dod_releases": H + "www.war.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=9&Site=945&max=10",
       "dod_contracts": H + "www.war.gov/DesktopModules/ArticleCS/RSS.ashx?ContentType=400&Site=945&max=10",
       "un_news": H + "news.un.org/feed/subscribe/en/news/all/rss.xml", "iaea": H + "www.iaea.org/feeds/topnews", "reliefweb_rss": H + "reliefweb.int/updates/rss.xml",
       "reliefweb_disasters": H + "reliefweb.int/disasters/rss.xml", "nato": H + "www.nato.int/cps/en/natohq/news.rss",
       "state_travel": H + "travel.state.gov/_res/rss/TAsTWs.xml", "fcdo_atom": H + "www.gov.uk/foreign-travel-advice.atom",
       "embassy_il": H + "il.usembassy.gov/category/alert/feed/", "embassy_ua": H + "ua.usembassy.gov/category/alert/feed/", "embassy_iq": H + "iq.usembassy.gov/category/alert/feed/",
       "embassy_lb": H + "lb.usembassy.gov/category/alert/feed/", "embassy_qa": H + "qa.usembassy.gov/category/alert/feed/",
       "netblocks": H + "mastodon.social/@netblocks.rss", "isw": H + "understandingwar.org/feed/", "usni": H + "news.usni.org/feed",
       "gdacs_rss": H + "www.gdacs.org/xml/rss.xml", "ukmto_page": H + "www.ukmto.org/recent-incidents"}
T0 = int(NOW)
GET = {
    "adsb.lol mil": H + "api.adsb.lol/v2/mil", "adsb.fi mil": H + "opendata.adsb.fi/api/v2/mil", "opensky world (anonymous)": H + "opensky-network.org/api/states/all",
    "faa nas status": H + "nasstatus.faa.gov/api/airport-events", "aviationweather isigmet": H + "aviationweather.gov/api/data/isigmet?format=json",
    "safeairspace": H + "safeairspace.net/",
    "tzevaadom live": H + "api.tzevaadom.co.il/notifications", "tzevaadom history": H + "api.tzevaadom.co.il/alerts-history",
    "ubilling ua alerts": H + "ubilling.net.ua/aerialalerts/", "siren.pp.ua": H + "siren.pp.ua/api/v3/alerts",
    "poland rso": H + "komunikaty.tvp.pl/komunikaty/wszystkie/wszystkie/0?_format=json", "wmo swic": H + "severeweather.wmo.int/v2/json/wmo_all.json",
    "ifrc alert hub": H + "alerthub.ifrc.org/",
    "usgs all_hour": H + "earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson", "emsc fdsn": H + "www.seismicportal.eu/fdsnws/event/1/query?limit=20&format=json",
    "geofon": H + "geofon.gfz-potsdam.de/fdsnws/event/1/query?limit=20&format=text", "gdacs api": H + "www.gdacs.org/gdacsapi/api/events/geteventlist/EVENTS4APP",
    "eonet": H + "eonet.gsfc.nasa.gov/api/v3/events?days=2", "lsa saf data service": H + "datalsasaf.lsasvcs.ipma.pt/PRODUCTS/",
    "lsa saf mtg wms": H + "lsa-saf.eumetsat.int/en/data/products/fire-products/",
    "gdelt2 lastupdate": "http://data.gdeltproject.org/gdeltv2/lastupdate.txt", "gdelt2 translated lastupdate": "http://data.gdeltproject.org/gdeltv2/lastupdate-translation.txt",
    "google news 1h": H + "news.google.com/rss/search?q=(missile%20OR%20airstrike%20OR%20drone%20attack)%20when%3A1h&hl=en-US&gl=US&ceid=US:en",
    "bing news rss": H + "www.bing.com/news/search?q=missile+strike&format=rss",
    "wikimedia pageviews hourly": H + "dumps.wikimedia.org/other/pageviews/2026/2026-12/",
    "ioda alerts": H + f"api.ioda.inetintel.cc.gatech.edu/v2/outages/alerts?from={T0 - 10800}&until={T0}", "ioda raw IR": H + f"api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/IR?from={T0 - 10800}&until={T0}",
    "ripestat routing IR": H + "stat.ripe.net/data/country-routing-stats/data.json?resource=ir&resolution=5m", "ripestat bgp state": H + "stat.ripe.net/data/country-resource-stats/data.json?resource=ir&resolution=5m",
    "yahoo brent 1m": H + "query1.finance.yahoo.com/v8/finance/chart/BZ=F?interval=1m&range=1d", "binance vision": H + "data-api.binance.vision/api/v3/ticker/24hr?symbol=PAXGUSDT",
    "polymarket gamma": H + "gamma-api.polymarket.com/events?limit=5&active=true&closed=false&tag_slug=geopolitics&order=volume24hr&ascending=false", "kalshi": H + "api.elections.kalshi.com/trade-api/v2/events?limit=2",
    "wallex usdt-tmn": H + "api.wallex.ir/v1/markets", "bitpin": H + "api.bitpin.ir/api/v1/mkt/tickers/", "bonbast": H + "www.bonbast.com/", "alanchand": H + "alanchand.com/en/currencies-price/usd",
    "moex imoex": H + "iss.moex.com/iss/engines/stock/markets/index/securities/IMOEX.json?iss.meta=off",
    "swpc kp": H + "services.swpc.noaa.gov/products/noaa-planetary-k-index.json", "swpc 1m kp": H + "services.swpc.noaa.gov/json/planetary_k_index_1m.json",
    "celestrak military": H + "celestrak.org/NORAD/elements/gp.php?GROUP=military&FORMAT=json", "launch library": H + "ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=3",
    "cdse s1 newest hormuz": H + "catalogue.dataspace.copernicus.eu/odata/v1/Products?$filter=Collection/Name%20eq%20%27SENTINEL-1%27%20and%20OData.CSC.Intersects(area=geography%27SRID=4326;POINT(56.3%2026.6)%27)&$orderby=PublicationDate%20desc&$top=3",
    "saveecobot": H + "api.saveecobot.com/output.json", "safecast": H + "api.safecast.org/measurements.json?order=captured_at+desc",
    "eurdep remon": H + "remon.jrc.ec.europa.eu/About/Rad-Data", "echerha border": H + "back.echerha.gov.ua/api/v4/workload/1",
    "deepstate history": H + "deepstatemap.live/api/history/last", "hormuz.now": H + "hormuz.now/", "sealagom": H + "www.sealagom.com/",
    "crisis24/osac": H + "www.osac.gov/Content/Browse/Report?subContentTypes=Alerts", "easa czib": H + "www.easa.europa.eu/en/domains/air-operations/czibs",
    "aisstream home": H + "aisstream.io/documentation", "barentswatch openapi": H + "live.ais.barentswatch.no/index.html",
}
GET.update({"rss " + k: v for k, v in RSS.items()})
GET.update({"telegram " + c: f"{H}t.me/s/{c}" for c in TG})
POST = {"hyperliquid xyz": (H + "api.hyperliquid.xyz/info", {"type": "allMids", "dex": "xyz"}), "hyperliquid dexs": (H + "api.hyperliquid.xyz/info", {"type": "perpDexs"}),
        "planetary computer s1 newest": (H + "planetarycomputer.microsoft.com/api/stac/v1/search", {"collections": ["sentinel-1-rtc"], "intersects": {"type": "Point", "coordinates": [56.3, 26.6]}, "limit": 3, "sortby": [{"field": "datetime", "direction": "desc"}]})}
ISO = re.compile(r"\b(20\d\d-[01]\d-[0-3]\d)[T ]([0-2]\d:[0-5]\d(?::[0-5]\d)?)(?:\.\d+)?\s*(Z|UTC|[+-]\d\d:?\d\d)?")
RFC = re.compile(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),? \d{1,2} [A-Z][a-z]{2} \d{4} \d\d:\d\d(?::\d\d)? ?(?:[+-]\d{4}|[A-Z]{2,4})?")
EPO = re.compile(r"(?<![\d.])(1[78]\d{8})(\d{3})?(?:\.\d+)?(?!\d)")
CMP = re.compile(r"(?<!\d)(20\d\d[01]\d[0-3]\d[0-2]\d[0-5]\d[0-5]\d)(?!\d)")


def newest(text):
    best = None
    for d, t, z in ISO.findall(text):
        t = t if len(t) == 8 else t + ":00"
        z = "+00:00" if z in ("", "Z", "UTC") else z if ":" in z else z[:3] + ":" + z[3:]
        try:
            v = dt.datetime.fromisoformat(f"{d}T{t}{z}").timestamp()
        except ValueError:
            continue
        if v <= NOW + 120 + (time.time() - NOW) and (best is None or v > best):
            best = v
    for m in RFC.finditer(text):
        try:
            v = email.utils.parsedate_to_datetime(m.group(0)).timestamp()
        except Exception:
            continue
        if v <= time.time() + 120 and (best is None or v > best):
            best = v
    for a, _ in EPO.findall(text):
        v = int(a)
        if v <= time.time() + 120 and (best is None or v > best):
            best = v
    for a in CMP.findall(text):
        try:
            v = dt.datetime.strptime(a, "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp()
        except ValueError:
            continue
        if v <= time.time() + 120 and (best is None or v > best):
            best = v
    return best


def fetch(url, data=None, timeout=25):
    h = {"User-Agent": UA, "Accept-Encoding": "gzip", "Origin": "https://khourix.github.io"}
    if data is not None:
        h["Content-Type"] = "application/json"
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h), timeout=timeout) as r:
        b = r.read(12_000_000)
        wire = len(b)
        if r.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
        return r.status, b, wire, r.headers, time.time() - t


def line(name, url, data=None, snip=140):
    try:
        st, b, wire, h, secs = fetch(url, data)
        text = b.decode("utf-8", "replace")
        n = newest(text)
        age = f"{(time.time() - n) / 60:.1f}" if n else "-"
        print(f"OK|{name}|{st}|{wire}|{len(b)}|{secs:.1f}s|cors={h.get('Access-Control-Allow-Origin') or '-'}|cache={(h.get('Cache-Control') or '-')[:40]}|age_min={age}|{' '.join(text.split())[:snip]}", flush=True)
        return text
    except Exception as e:
        print(f"FAIL|{name}|{type(e).__name__}: {str(e)[:160]}", flush=True)


def sockets():
    try:
        import websocket
    except ImportError:
        print("FAIL|websockets|no websocket-client")
        return
    jobs = [("emsc ws", "wss://www.seismicportal.eu/standing_order/websocket", None, 60),
            ("ripe ris live", "wss://ris-live.ripe.net/v1/ws/?client=kestrel-probe", json.dumps({"type": "ris_subscribe", "data": {"host": "rrc00", "type": "UPDATE"}}), 10),
            ("tzevaadom ws", "wss://ws.tzevaadom.co.il/socket?platform=WEB", None, 30),
            ("bluesky jetstream", "wss://jetstream2.us-east.bsky.network/subscribe?wantedCollections=app.bsky.feed.post", None, 10),
            ("hyperliquid ws", "wss://api.hyperliquid.xyz/ws", json.dumps({"method": "subscribe", "subscription": {"type": "allMids", "dex": "xyz"}}), 10)]
    for name, url, sub, secs in jobs:
        try:
            ws = websocket.create_connection(url, timeout=12, header=["User-Agent: " + UA], origin="https://www.tzevaadom.co.il" if "tzeva" in url else None)
            if sub:
                ws.send(sub)
            t, n, first = time.time(), 0, ""
            while time.time() - t < secs:
                try:
                    m = ws.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                n += 1
                first = first or str(m)[:160]
            ws.close()
            print(f"OK|{name}|connected|{n} messages in {secs}s|{first}", flush=True)
        except Exception as e:
            print(f"FAIL|{name}|{type(e).__name__}: {str(e)[:160]}", flush=True)


def cadence():
    """The same feeds once a minute for 16 minutes: when does the content change, and how old is the newest item then?"""
    names = ["adsb.lol mil", "adsb.fi mil", "gdelt2 lastupdate", "gdelt2 translated lastupdate", "google news 1h", "telegram kpszsu", "telegram ClashReport", "rss aljazeera",
             "emsc fdsn", "usgs all_hour", "ubilling ua alerts", "ioda raw IR", "yahoo brent 1m", "rss timesofisrael", "tzevaadom history", "polymarket gamma"]
    seen = {n: [] for n in names}
    for k in range(16):
        t = time.time()
        for n in names:
            u = GET[n]
            if n == "ioda raw IR":
                u = H + f"api.ioda.inetintel.cc.gatech.edu/v2/signals/raw/country/IR?from={int(t) - 10800}&until={int(t)}"
            try:
                st, b, wire, h, secs = fetch(u, timeout=15)
                v = newest(b.decode("utf-8", "replace"))
                seen[n].append(round((time.time() - v) / 60, 1) if v else None)
            except Exception as e:
                seen[n].append("x" + str(getattr(e, "code", "")))
        time.sleep(max(0, 60 - (time.time() - t)))
    for n, v in seen.items():
        print(f"CADENCE|{n}|age of the newest item in minutes, once a minute: {v}", flush=True)


def keyed():
    """Two feeds Kestrel already holds a key for: which FIRMS sets the area API lists, and the live Ukraine alerts. The keys are masked by Actions."""
    k = os.environ.get("FIRMS_MAP_KEY", "")
    if k:
        try:
            _, b, *_ = fetch(f"https://firms.modaps.eosdis.nasa.gov/api/data_availability/csv/{k}/ALL")
            print("OK|firms data availability|" + b.decode().replace("\n", " ; ")[:1500], flush=True)
            for src in ("VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "MODIS_NRT"):
                _, b, *_ = fetch(f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{k}/{src}/22,25,64,53/1")
                rows = [r.split(",") for r in b.decode().split("\n")[1:] if r]
                h = b.decode().split("\n")[0].split(",")
                i, j = h.index("acq_date"), h.index("acq_time")
                ts = sorted({r[i] + " " + r[j].zfill(4) for r in rows})
                print(f"OK|firms {src}|{len(rows)} rows|passes {ts[-6:]}|now {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H%M}", flush=True)
        except Exception as e:
            print(f"FAIL|firms|{type(e).__name__}", flush=True)
    k = os.environ.get("ALERTS_IN_UA_TOKEN", "")
    if k:
        try:
            req = urllib.request.Request("https://api.alerts.in.ua/v1/alerts/active.json", headers={"Authorization": "Bearer " + k, "User-Agent": "kestrel-probe"})
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read().decode()
            d = json.loads(b)
            print(f"OK|alerts.in.ua active|{len(d.get('alerts', []))} alerts now|{ {a.get('alert_type') for a in d.get('alerts', [])} }|{json.dumps(d.get('meta'))}", flush=True)
        except Exception as e:
            print(f"FAIL|alerts.in.ua|{type(e).__name__} {getattr(e, 'code', '')}", flush=True)


if __name__ == "__main__":
    for n, u in GET.items():
        line(n, u)
        time.sleep(0.4)
    for n, (u, d) in POST.items():
        line(n, u, d, 600)
    keyed()
    sockets()
    if "--cadence" in sys.argv:
        cadence()
