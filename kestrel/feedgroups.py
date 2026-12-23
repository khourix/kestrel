"""What changed: a name for each item that stays the same on every run, and the event it belongs to (standard library only).

One event can reach the list by several roads: a ship attacked is in UKMTO's report, turns on the sea lane's tripwire and with it the
theatre's; a base that empties is a radar pass, a tripwire at the base and the theatre's tripwire. Each road keeps its own item, with its
own `id`, and the ones that tell of the same event carry the same `group`: the id of the item that says most about it. An item alone in
its event has no group, so the app shows one row per group or, without one, per item.
"""
import datetime as dt
import re

import tells

TELL = {**{x["name"]: x["id"] for x in tells.TELLS}, "Strike wave": "strikewave"}
OFFICIAL = (("US travel advisories", "us"), ("US ordered", "leave"), ("UK travel advice", "uk"), ("CrisisWatch", "cw"))
NEAR = 1        # days between a radar pass and the tripwire it sets off, which is dated by the run that read the pass


def ident(f):
    """The item's id, from what it is about and never from its wording or its count, which can change while the day runs."""
    k, day, to = f["kind"], f["date"][:10], f.get("to") or {}
    about = {"tell": f"{f['theatre']}-{TELL.get(f['title'], slug(f['title']))}", "base": to.get("id"), "attack": to.get("id"), "fire": f["theatre"], "level": f["theatre"],
             "official": f"{f['theatre']}-{next((s for head, s in OFFICIAL if f['title'].startswith(head)), slug(f['title']))}",
             "alert": f.get("_id") or f"{to.get('id')}-{slug(f['title'])}",
             "place": f"{to.get('id')}-{slug((f.get('detail') or '').split('·')[-1])}"}.get(k)
    return "-".join(x for x in (k, day, about) if x)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40]


def _days(a, b):
    return abs((dt.date.fromisoformat(a["date"][:10]) - dt.date.fromisoformat(b["date"][:10])).days)


def _nearest(f, items, days=0):
    """Of the items within `days` of f, the nearest; of two as near, the first by id, so every run chooses the same."""
    return min((x for x in items if _days(f, x) <= days), key=lambda x: (_days(f, x), x["id"]), default=None)


def head(f, items):
    """The item that says most about f's event, or None when f stands alone or says most itself."""
    of = lambda kind, **to: [x for x in items if x["kind"] == kind and all((x.get("to") or {}).get(k) == v for k, v in to.items())]
    if f["kind"] == "place" and "Tripwires" in (f.get("detail") or "") and not f["title"].startswith("0 "):
        view, pid = f["to"]["view"], f["to"]["id"]
        if view == "base":
            return _nearest(f, of("base", id=pid), NEAR)
        if view == "lane":
            return _nearest(f, of("attack", view="lane", id=pid))
        return _nearest(f, [x for x in of("tell") if x.get("_place") == (view, pid)], NEAR)
    if f["kind"] == "tell":
        kind, pid = f.get("_place") or (None, None)
        what = TELL.get(f["title"])
        if what == "bases":
            here = [x for x in of("base") if x.get("tier") == "key" and (x["to"]["id"] == pid if kind == "base" else x["theatre"] == f["theatre"])]
            return _nearest(f, here, NEAR)
        if what == "strikewave":        # from the count of alert waves, beside the tripwire that reads the same count
            return _nearest(f, [x for x in of("tell") if TELL.get(x["title"]) == "wave" and x["theatre"] == f["theatre"]])
        if what == "sea":
            return _nearest(f, [x for x in of("attack") if (x["to"]["id"] == pid if kind == "lane" else x["theatre"] == f["theatre"])])
    if f["kind"] == "alert" and f.get("hazard") == "earthquake" and not f["detail"].startswith("GDACS"):     # USGS and GDACS on one earthquake
        same = [x for x in items if x["kind"] == "alert" and x.get("hazard") == "earthquake" and _days(f, x) == 0 and x["to"] == f["to"]]
        size = lambda x: float((re.match(r"M (\d+(?:\.\d+)?)", x["title"]) or [0, 0])[1])
        if size(f) >= max(map(size, same)):       # GDACS lists only the large ones, so its alert is the day's strongest there
            return next((x for x in same if x["detail"].startswith("GDACS")), None)
    return None


def stamp(items):
    """-> copies of the items, each with its id and, where several tell of one event, their group, and without the private keys the feed
    carried them with. Copies, since the feed's own rows are read more than once in a run."""
    items, seen = [dict(f) for f in items], {}
    for f in items:
        f["id"] = ident(f)
        seen[f["id"]] = n = seen.get(f["id"], 0) + 1
        if n > 1:
            f["id"] += f"-{n}"
    heads = {f["id"]: h["id"] for f in items for h in [head(f, items)] if h}
    for f in items:
        at = f["id"]
        while at in heads:      # a place's tripwire leads to the theatre's, and that to the base
            at = heads[at]
        if at != f["id"] or f["id"] in heads.values():
            f["group"] = at
    for f in items:
        for k in [k for k in f if k.startswith("_")]:
            del f[k]
    return items
