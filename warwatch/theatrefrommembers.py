"""K9 (KESTREL_SPEC.md 16, PER_COUNTRY.md phase 5b): a theatre's reading from its core members' summed signals. Standard
library only.

For each of the 17 theatres and each family route B adds up (data/theatre_weights.json "families"), the build adds one series
summed over the theatre's core members' country record, by the same rules route B uses (theatresums: sum, pool, strongest), and
takes the theatre-box series it replaces out of the composite (scored False, replaced_by set; model.evidence still reads them,
and so do the tripwires and the record, by id), where the family tracks the box (TRACKS below); elsewhere the sum is shown
beside the box, unscored. Box series whose family has no member sum (ship traffic, GNSS boxes, naval warnings, markets, flights,
bases...) stay in the composite until they are filed by lane (K9 scope, note a). Each series says which it is: `basis` "summed"
or "box".

The chance model is not touched: route A, route B and the blend fail their gates (THEATRE_ROUTES.md), so forward/theatre/log.csv
keeps active 0 and only the composite reads the sums. config.THEATRE_FROM_MEMBERS switches it; config.THEATRE_SUMS_SINCE dates
the switch, so What changed and the feed read the day's level moves as the switch, not as news.

Member shares (section 5.5, K9 scope note e): each core member's part of the warning in the summed families, weighted by the
family's domain and normalised over the core; none when no family reads a warning.
"""
import datetime as dt
import json
import os
import re
import statistics

import config as C
import countryfamilies as CF
import countrysignals as CS
import theatremodel as TM
import theatres as T
import theatresums as TS

# country family -> the theatre-box series it replaces in the composite ({t} is the theatre). news_preforce adds up CAMEO 13 and
# 15, so it replaces the box's pre-force index and both of its parts; sea_incidents (UKMTO, filed under the nearest country)
# replaces the box copy, so the composite reads one incidents series
BOX = {
    "news_conflict": ("gdelt_fight_{t}",),
    "news_preforce": ("gdelt_preforce_{t}", "gdelt_posture_{t}", "gdelt_threat_{t}"),
    "fires": ("firms_{t}",),
    "air_mil": ("adsb_{t}_mil",),
    "air_badgps": ("gpsjam_{t}",),
    "net_blocked": ("ooni_{t}",),
    "airspace_warn": ("notam_{t}",),
    "news_headlines": ("news_{t}",),
    "sea_incidents": ("ukmto_{t}",),
    "net_bgp": ("ioda_bgp_{t}",),
    "net_ping": ("ioda_ping_{t}",),
    "web_traffic": ("cfr_http_{t}",),
    "net_flows": ("cfr_flows_{t}",),
    "port_calls": ("ports_{t}",),
}
# Where a summed series may replace its box (KESTREL_SPEC.md K9, review 6433309298): data/member_tracks.json, written by
# tools/member-tracks.py from docs/PHASE3_GATE.md. A family the gate tested replaces its box only in the theatres where the core
# members' sum tracks the box (r >= 0.5); GPSJam, FIRMS and ADS-B are filed by the country under the point, so flights and
# jamming over the sea or a neighbour's ground drop out of a core sum. Two families the gate did not test are built the way a
# tested one is: news_conflict is GDELT over the same countries as news_preforce (sources.gdelt_series over C.GDELT_CC), so it
# replaces where that tracks; IODA's and Cloudflare's box reads one country (catalog.IODA), so a sum replaces it only where that
# country is the theatre's only core member, which makes the sum the box. Everywhere else the box stays in the composite and the
# sum is shown beside it, unscored.
HERE = os.path.dirname(os.path.abspath(__file__))
TRACKS = os.path.join(HERE, "data", "member_tracks.json")
GATE_DOC = os.path.join(HERE, "..", "docs", "PHASE3_GATE.md")
LIKE = {"news_conflict": "news_preforce"}
ONE_COUNTRY = ("net_bgp", "net_ping", "web_traffic", "net_flows")
RECENT, GAP, YEAR = 7, 30, 365     # the window a daily score compares (stats.score_series): the newest 7 days against the year before the newest 30


def on():
    return bool(getattr(C, "THEATRE_FROM_MEMBERS", False))


def quiet(day):
    """True on the switch day and the day after (config.THEATRE_SUMS_SINCE): a theatre level that moves then moved with the method."""
    since = getattr(C, "THEATRE_SUMS_SINCE", None)
    if not since or not on():
        return False
    return since <= day <= (dt.date.fromisoformat(since) + dt.timedelta(days=1)).isoformat()


def _iso2():
    import countries as K
    return {r["iso3"]: r["iso2"] for r in K.load()}


def _names():
    import countries as K
    return {r["iso3"]: r["name"] for r in K.load()}


def _pts(vals, read, fam, kind, iso2, cut):
    return TM.member_points(vals, read, fam, kind, iso2, cut)


def family_points(fam, spec, pool, core2, vals, read, cut):
    """-> (points {day: value}, the member iso2 that gave a strongest family or None) for one theatre's family."""
    kind = spec["kind"]
    if spec["how"] == "strongest":
        sign = 1 if spec["direction"] == "up" else -1
        best, pick = None, None
        for iso in core2:
            p = _pts(vals, read, fam, kind, iso, cut)
            z = TM._score(p, kind)
            if z is not None and (best is None or sign * z > best):
                best, pick = sign * z, (p, iso)
        return pick if pick else ({}, None)
    if spec["how"] == "sum":
        return TS.summed({iso: _pts(vals, read, fam, kind, iso, cut) for iso in core2}, cut), None
    den, mn = pool[fam]["denominator"], pool[fam]["minimum"]
    return TS.pooled({iso: _pts(vals, read, fam, kind, iso, cut) for iso in core2},
                     {iso: _pts(vals, read, den, "count", iso, cut) for iso in core2}, mn, cut), None


# families the country pages do not list, named here for the sums that read them
NAMES = {"tr_preforce": "Threats and shows of force in other-language news"}


def family_name(fam):
    """The family's name in plain words. A family with neither a line nor a name here stops the build's tests, not the reader."""
    return CS.METRICS[fam][1] if fam in CS.METRICS else NAMES[fam]


def _series(t, fam, spec, pts, members, strongest, names):
    lab = family_name(fam)
    met = CS.METRICS.get(fam) or ((), fam, "", "", "", "", "")
    who = [names.get(c, c) for c in members]
    if strongest:
        label = f"{lab}, the strongest of {', '.join(who)} ({names.get(strongest, strongest)} today)"
    else:
        label = f"{lab}, summed over {', '.join(who)}" if len(who) > 1 else f"{lab}, {who[0]}" if who else lab
    return dict(id=f"sum_{fam}_{t}", label=label, domain=CF.domain(fam), theatre=t, kind="daily", lag=bool(CF.lagging(fam)),
                why=met[4] if len(met) > 4 else "", direction=spec["direction"], needs=[], drop=0, url=met[6] if len(met) > 6 else "",
                sub=CF.group(fam) or "", every=None, scored=True, scale=TM.SCALE[spec["kind"]], points=sorted(pts.items())[-TM.KEEP:],
                score=None, status="ok" if pts else "collecting", error="" if pts else "no member has this family yet",
                basis="summed", family=fam, members=list(members), strongest=strongest)


def build(record, today, m=None, spec=None):
    """-> ({theatre: [summed series]}, {theatre: {member iso3: {family: part}}}) for the 17 theatres (provisional theatres have
    no box composite to replace). record: (vals, read) as countrysignals.load gives it."""
    m = m or TM._json(TM.WEIGHTS)
    if not m:
        return {}, {}
    spec = spec or T.load()
    vals, read = record
    iso2, names = _iso2(), _names()
    out, parts = {}, {}
    for t, mm in spec["theatres"].items():
        if mm.get("status") or t not in C.THEATRES:
            continue
        core = [c for c in mm["core"] if c in iso2]
        core2 = [iso2[c] for c in core]
        back = {iso2[c]: c for c in core}
        ss, pp = [], {c: {} for c in core}
        for fam, fs in m["families"].items():
            cut = (today - dt.timedelta(days=fs["lag"])).isoformat()
            pts, pick = family_points(fam, fs, m.get("pool") or {}, core2, vals, read, cut)
            if not pts:
                continue
            ss.append(_series(t, fam, fs, pts, core, back.get(pick), names))
            for c, v in member_parts(fam, fs, m.get("pool") or {}, core2, vals, read, cut, pick).items():
                pp[back[c]][fam] = v
        out[t], parts[t] = ss, pp
    return out, parts


def _window(pts, end):
    """(newest RECENT days' mean, the median of the year before the newest GAP days) of {day: value} up to `end`, or None."""
    e = dt.date.fromisoformat(end)
    rec = [v for d, v in pts.items() if (e - dt.date.fromisoformat(d)).days < RECENT]
    lo, hi = (e - dt.timedelta(days=GAP + YEAR)).isoformat(), (e - dt.timedelta(days=GAP)).isoformat()
    base = [v for d, v in pts.items() if lo < d <= hi]
    if len(rec) < 4 or len(base) < 30:
        return None
    return statistics.fmean(rec), statistics.median(base)


def member_parts(fam, spec, pool, core2, vals, read, cut, pick=None):
    """{member iso2: its push in the family's warning direction, 0 or more}: for a sum, the member's own newest week against its
    own usual; for a pooled share, the same on the share times the member's denominator; for a strongest family, the member
    that gave it takes the whole family."""
    sign = 1 if spec["direction"] == "up" else -1
    if spec["how"] == "strongest":
        return {pick: 1.0} if pick else {}
    out = {}
    for iso in core2:
        w = _window(_pts(vals, read, fam, spec["kind"], iso, cut), cut)
        if not w:
            continue
        push = sign * (w[0] - w[1])
        if spec["how"] == "pool":
            d = _window(_pts(vals, read, pool[fam]["denominator"], "count", iso, cut), cut)
            push *= d[0] if d else 0.0
        out[iso] = max(0.0, push)
    return out


def shares(parts, series, weights):
    """{member iso3: share} of a theatre's reading. parts: build()'s parts for the theatre; series: its scored summed series (each
    with score); weights: the composite's domain weights for the theatre. A family counts with its z in the warning direction
    times its domain's weight, split between members by their push; {} when no family reads a warning."""
    by_dom = {}
    for s in series:
        sc = s.get("score")
        if not sc or not s.get("scored", True):    # a sum shown beside its box (context) is not in the reading
            continue
        z = sc["z"] if s["direction"] == "up" else -sc["z"]
        if z > 0:
            by_dom.setdefault(s["domain"], []).append((s["family"], z))
    tot = {}
    for dom, fz in by_dom.items():
        w = (weights or {}).get(dom, 0.0) / len(fz)
        for fam, z in fz:
            push = {c: p.get(fam, 0.0) for c, p in parts.items()}
            s = sum(push.values())
            if s <= 0:
                continue
            for c, v in push.items():
                tot[c] = tot.get(c, 0.0) + w * z * v / s
    total = sum(tot.values())
    if total <= 0:
        return {}
    return {c: round(v / total, 3) for c, v in tot.items()}


def gate_tracks(md):
    """{country metric: [theatres where the core sum tracks the box]} from docs/PHASE3_GATE.md's tables."""
    out, fam = {}, None
    for line in md.splitlines():
        m = re.match(r"Country metric `([a-z_]+)`", line)
        if m:
            fam = m.group(1)
            out.setdefault(fam, [])
            continue
        if line.startswith("### "):
            fam = None
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if fam and len(c) > 2 and c[1] == "tracks":
            out[fam].append(c[0])
    return {k: sorted(v) for k, v in out.items()}


def build_tracks(md, spec, ioda, iso3_of):
    """data/member_tracks.json: {family: [theatres where its sum replaces the box]}. ioda: catalog.IODA (theatre -> iso2)."""
    gate = gate_tracks(md)
    rep = dict(gate)
    for fam, like in LIKE.items():
        rep[fam] = list(gate.get(like, []))
    one = sorted(t for t, cc in ioda.items() if t in spec["theatres"] and spec["theatres"][t]["core"] == [iso3_of.get(cc)])
    for fam in ONE_COUNTRY:
        rep[fam] = one
    return {"about": "Written by tools/member-tracks.py from docs/PHASE3_GATE.md, catalog.IODA and data/theatres.json; do not edit "
                     "by hand. Each family's summed series replaces its theatre-box series only in these theatres (theatrefrommembers.py).",
            "replace": {k: rep[k] for k in sorted(rep)}}


def tracks(path=TRACKS):
    try:
        with open(path) as f:
            return {k: set(v) for k, v in json.load(f)["replace"].items()}
    except (OSError, ValueError, KeyError):
        return {}


def apply(series, summed, where=None):
    """Adds the summed series to the build's series list. A summed series replaces its box series in the composite (box: scored
    False, replaced_by set) only where its family tracks the box in that theatre (`where`, data/member_tracks.json), it has
    the points to be scored, and at least one of its boxes is scored; otherwise it is shown beside the box, unscored (`context` True). Box series left in the composite
    are marked basis "box". -> how many box series were replaced."""
    import stats
    where = tracks() if where is None else where
    by_id = {s["id"]: s for s in series}
    n = 0
    for t, ss in summed.items():
        for s in ss:
            boxes = [by_id[tpl.format(t=t)] for tpl in BOX.get(s["family"], ()) if tpl.format(t=t) in by_id]
            # a sum takes the scored status of the boxes it stands for: a box kept out of the score (catalog.ZERO_WEIGHT,
            # NOT_TESTED) keeps its sum out too
            ok = (s["status"] == "ok" and t in where.get(s["family"], ()) and len(s["points"]) >= stats.min_points(s["kind"])
                  and any(b.get("scored", True) for b in boxes))
            if ok:
                for b in boxes:
                    if b.get("scored", True):
                        b["scored"], b["replaced_by"] = False, s["id"]
                        n += 1
            else:
                s["scored"], s["context"] = False, True
                if CF.kind(s["family"]) == "level":
                    s["scale"] = CF.shown_scale(s["family"])   # as the country's own page scores it
            series.append(s)
    for s in series:
        s.setdefault("basis", "box")
    return n
