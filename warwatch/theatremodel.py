"""Phase 5b: each theatre's 30-day chance built from its countries, in shadow (standard library only).
docs/THEATRE_ROUTES_PLAN.md sets the rules; warwatch/validate_theatres.py fits data/theatre_weights.json.

    route B  log-odds = intercept + theatre offset + codebook history terms + sum of family weight x evidence / 5, where the
             evidence is the theatre sum of its core members' country record (theatresums.py), scored as the build scores a
             daily series
    route A  raw = 1 - prod(1 - w x p) over core (w 1) and spillover (w 0.5) members' escalation-week chances
             (countrymodel.py); log-odds = a + theatre's a + b x logit(raw)
    each is pulled toward the theatre's base rate; the fit's rule picks route A, route B, or an even blend in log-odds

The build calls shadow() once a day. It appends one row per theatre, the provisional ones included, to forward/theatre/log.csv,
hash-chained like forward/log.csv. Nothing here changes the page: `active` stays 0.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import os

import countrysignals as CS
import stats
import theatres as T
import theatresums as TS

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
ROOT = os.path.dirname(HERE)
WEIGHTS = os.path.join(DATA, "theatre_weights.json")
FORWARD = os.path.join(ROOT, "forward", "theatre", "log.csv")
KEEP = 450                       # newest points a score sees, as in the fit
READ_DAYS = 2 * KEEP             # a sum needs its members' points further back than one score when a member has gaps
SCALE = {"count": "count", "share": ("share", 1.0), "level": None}
SOURCE = {m: s for s, fs in CS.FIELDS.items() for m in fs}
FIRES = ("fires_n20", "fires_n21")
FIELDS = ["date", "theatre", "provisional", "route", "p", "lo", "hi", "base", "level", "p_a", "p_b", "drivers", "active", "model",
          "prev_hash", "hash"]


def _json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


def shrink(p, base, gamma, phi):
    return max(sigmoid(logit(base) + gamma * (logit(p) - logit(base))), phi * base)


def member_points(vals, read, metric, kind, iso2, cut):
    """{day: value} for one country on or before cut: counts read a read day with no row as 0, fires are the mean of the
    satellites read that day, shares and levels are the days with a value (validate_country.load_record)."""
    if metric == "fires":
        out = {}
        for d in sorted(set(read.get("firms_n20", [])) | set(read.get("firms_n21", []))):
            if d <= cut:
                got = [vals.get(m, {}).get(iso2, {}).get(d, 0.0) for m, s in zip(FIRES, ("firms_n20", "firms_n21")) if d in read.get(s, [])]
                out[d] = sum(got) / len(got)
        return out
    mine = vals.get(metric, {}).get(iso2, {})
    if kind == "count":
        return {d: mine.get(d, 0.0) for d in read.get(SOURCE[metric], []) if d <= cut}
    return {d: v for d, v in mine.items() if d <= cut}


def _score(pts, kind):
    pts = sorted(pts.items())[-KEEP:] if isinstance(pts, dict) else pts
    r = stats.score_series(pts, "daily", scale=SCALE[kind]) if pts else None
    return None if r is None else r["z"]


def evidence(vals, read, core2, m, today):
    """{family: evidence 0..5} for one theatre from its core members (iso2), by the fit's rules for adding them up."""
    out = {}
    for f, spec in m["families"].items():
        cut = (today - dt.timedelta(days=spec["lag"])).isoformat()
        sign = 1 if spec["direction"] == "up" else -1
        how = spec["how"]
        if how == "strongest":
            es = []
            for iso in core2:
                z = _score(member_points(vals, read, f, spec["kind"], iso, cut), spec["kind"])
                if z is not None:
                    es.append(min(5.0, max(0.0, sign * z)))
            if es:
                out[f] = max(es)
            continue
        if how == "sum":
            s = TS.summed({iso: member_points(vals, read, f, spec["kind"], iso, cut) for iso in core2}, cut)
        else:
            den, mn = m["pool"][f]["denominator"], m["pool"][f]["minimum"]
            s = TS.pooled({iso: member_points(vals, read, f, spec["kind"], iso, cut) for iso in core2},
                          {iso: member_points(vals, read, den, "count", iso, cut) for iso in core2}, mn, cut)
        z = _score(s, spec["kind"])
        if z is not None:
            out[f] = min(5.0, max(0.0, sign * z))
    return out


def history(starts, today):
    """validate.py's three history terms on `today` from the theatre's labelled event starts (ISO dates) before it."""
    o = today.toordinal()
    before = [dt.date.fromisoformat(d).toordinal() for d in starts if dt.date.fromisoformat(d).toordinal() < o]
    h1 = min(sum(e >= o - 365 for e in before), 3) / 3
    h3 = min(sum(e >= o - 1095 for e in before), 5) / 5
    since = min(o - max(before), 3650) if before else 3650
    return [h1, h3, math.log1p(since) / math.log1p(3650)]


def _zb(th, t, hist, ev):
    terms = {f"history {k + 1}": c * h for k, (c, h) in enumerate(zip(th["hist"], hist))}
    terms.update({f: w * ev.get(f, 0.0) / 5.0 for f, w in th["w"].items()})
    return th["intercept"] + th["offset"].get(t, 0.0) + sum(terms.values()), terms


def _raw_a(mem, weights, chance):
    q = 1.0
    for c, role in mem:
        p = chance.get(c)
        if p is not None and weights.get(role, 0) > 0:
            q *= 1 - weights[role] * p
    return 1 - q


def _za(th, t, raw):
    return th["a0"] + th["a"].get(t, 0.0) + th["b"] * logit(raw)


def _pct(xs, q):
    xs = sorted(xs)
    return xs[int(math.floor(q * (len(xs) - 1)))] if q < 0.5 else xs[int(math.ceil(q * (len(xs) - 1)))]


def predict(m, t, hist, ev, mem, chance, usual=None):
    """-> dict(p, lo, hi, base, level, p_a, p_b, route, drivers) for one theatre. mem: [(iso3, role)]; chance: {iso3: escalation
    chance}; usual: {iso3: the country's base rate of escalation weeks}, against which a member's push is measured."""
    base = m["base"].get(t, m["pooled_base"])
    sa, sb = m["shrink"]["A"], m["shrink"]["B"]
    pubA = lambda th, raw: shrink(sigmoid(_za(th, t, raw)), base, sa["gamma"], sa["phi"])
    pubB = lambda th: shrink(sigmoid(_zb(th, t, hist, ev)[0]), base, sb["gamma"], sb["phi"])
    raw = _raw_a(mem, m["chance_weights"], chance)
    p_a, p_b = pubA(m["A"]["theta"], raw), pubB(m["B"]["theta"])
    choice = m["choice"]
    pick = {"A": lambda a, b: a, "B": lambda a, b: b, "blend": lambda a, b: sigmoid((logit(a) + logit(b)) / 2)}[choice]
    p = pick(p_a, p_b)
    bs = [pick(pubA(ta, raw), pubB(tb)) for ta, tb in zip(m["A"]["boot"], m["B"]["boot"])]
    lo, hi = (_pct(bs, 0.05), _pct(bs, 0.95)) if bs else (p, p)
    # drivers: route B's terms (evidence reads 0 at a family's usual); route A's members, each as the change in log-odds from
    # the member at its usual escalation rate to its chance today
    terms = {}
    usual = usual or {}
    if choice in ("B", "blend"):
        k = 0.5 if choice == "blend" else 1.0
        terms.update({n: k * v for n, v in _zb(m["B"]["theta"], t, hist, ev)[1].items()})
    if choice in ("A", "blend"):
        k = 0.5 if choice == "blend" else 1.0
        za = _za(m["A"]["theta"], t, raw)
        for c, role in mem:
            if c in chance and c in usual and m["chance_weights"].get(role, 0) > 0:
                calm = dict(chance, **{c: usual[c]})
                terms[c] = k * (za - _za(m["A"]["theta"], t, _raw_a(mem, m["chance_weights"], calm)))
    top = [f"{n}:{v:+.2f}" for n, v in sorted(terms.items(), key=lambda kv: -kv[1]) if v > 0.005][:3]
    return {"p": p, "lo": min(lo, p), "hi": max(hi, p), "base": base, "level": m["levels"][sum(p >= b for b in m["bands"])],
            "p_a": p_a, "p_b": p_b, "route": choice, "drivers": ";".join(top)}


def chances(today=None, m=None, spec=None, per=None, base=None):
    """-> {theatre: predict(...)} for every theatre in theatres.json. per: {iso3: countrymodel.predict(...)} (computed when absent)."""
    m = m or _json(WEIGHTS)
    if not m:
        return {}
    spec = spec or T.load()
    today = today or dt.datetime.now(dt.timezone.utc).date()
    if per is None:
        import countrymodel as CM
        per = CM.chances(today=today, base=base)
    chance = {c: v["p_esc"] for c, v in per.items()}
    import countrymodel as CM
    usual = ((CM._json(CM.WEIGHTS) or {}).get("base") or {}).get("esc", {})
    import countries as K
    iso2 = {r["iso3"]: r["iso2"] for r in K.load()}
    now = dt.datetime.combine(today, dt.time(12), dt.timezone.utc)
    vals, read = CS.load(base=base, now=now, days=READ_DAYS)
    scope = T.scope()
    out = {}
    for t, mm in spec["theatres"].items():
        since = T.watched_from(t, spec).isoformat()
        starts = [d for d in T.theatre_dates(t, events=scope, d=spec) if d >= since]
        ev = evidence(vals, read, [iso2[c] for c in mm["core"]], m, today)
        mem = [(c, r) for r in ("core", "spillover", "party") for c in mm[r]]
        v = predict(m, t, history(starts, today), ev, mem, chance, usual)
        v["provisional"] = int(bool(mm.get("status")))
        out[t] = v
    return out


def _digest(prev, row):
    body = "|".join(str(row[k]) for k in FIELDS[:-2])
    return hashlib.sha256((prev + "|" + body).encode()).hexdigest()


def _last(path):
    try:
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        return rows[-1] if rows else None
    except OSError:
        return None


def forward_append(per, version, day, path=None):
    """Appends one row per theatre for `day`, once per UTC day, each row's hash covering the previous row's."""
    path = path or FORWARD
    last = _last(path)
    if not per or (last and last["date"] >= day):
        return 0
    prev = last["hash"] if last else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        if not last:
            w.writeheader()
        for t in sorted(per):
            v = per[t]
            r = {"date": day, "theatre": t, "provisional": v["provisional"], "route": v["route"], "p": f"{v['p']:.5f}", "lo": f"{v['lo']:.5f}",
                 "hi": f"{v['hi']:.5f}", "base": f"{v['base']:.5f}", "level": v["level"], "p_a": f"{v['p_a']:.5f}", "p_b": f"{v['p_b']:.5f}",
                 "drivers": v["drivers"], "active": 0, "model": version}
            r["prev_hash"] = prev
            r["hash"] = prev = _digest(prev, r)
            w.writerow(r)
    return len(per)


def forward_verify(path=None):
    """-> (ok, first bad row number or None, rows)."""
    prev, rows = "0" * 64, []
    if not os.path.exists(path or FORWARD):
        return True, None, rows
    with open(path or FORWARD, newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 1):
            if r["prev_hash"] != prev or _digest(prev, r) != r["hash"]:
                return False, i, rows
            prev = r["hash"]
            rows.append(r)
    return True, None, rows


def shadow(today=None, path=None, per=None, base=None):
    """The build's daily call: theatre chances for today to the forward record. Returns rows appended (0 when today's are there)."""
    m = _json(WEIGHTS)
    if not m:
        return 0
    today = today or dt.datetime.now(dt.timezone.utc).date()
    last = _last(path or FORWARD)
    if last and last["date"] >= today.isoformat():
        return 0
    return forward_append(chances(today=today, m=m, per=per, base=base), m["version"], today.isoformat(), path=path)
