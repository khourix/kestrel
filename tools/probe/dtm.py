"""One-off: do the DTM API's version 2 national figures equal the version 3 ones stored on 21 December 2026? Counts only.
Removed after its run."""
import collections
import gzip
import json
import os
import time
import urllib.parse
import urllib.request

KEY = os.environ["DTM_API_KEY"]
OLD = json.loads(gzip.open("dtm-20261221T065011Z.json.gz").read())["countries"]


def ask(path, **q):
    url = "https://dtmapi.iom.int/" + path + "?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={
                "User-Agent": "kestrel-lake/1.0", "Ocp-Apim-Subscription-Key": KEY}), timeout=60) as r:
            p = json.loads(r.read())
        return p.get("result") or [], p.get("errorMessages")
    except Exception as e:
        return [], str(e)[:120].replace(KEY, "***")


def rounds(rows):
    out = collections.defaultdict(int)
    for r in rows:
        out[(r.get("operation"), r.get("roundNumber"), str(r.get("reportingDate"))[:10])] += int(r.get("numPresentIdpInd") or 0)
    return out


shown = False
for code in sorted(OLD):
    v3, v2 = OLD[code], ask("v2/IdpAdmin0Data", Admin0Pcode=code, FromReportingDate="2023-12-22")
    rows, msg = v2
    if rows and not shown:
        shown = True
        print("v2 fields", json.dumps(rows[0]))
        print("fields v3 has and v2 lacks:", sorted(set(v3[0]) - set(rows[0])), "| the other way:", sorted(set(rows[0]) - set(v3[0])))
    a, b = rounds(v3), rounds(rows)
    same = sum(1 for k in a if k in b and a[k] == b[k])
    differ = [(k, a[k], b[k]) for k in a if k in b and a[k] != b[k]]
    print(f"{code} v3 rows={len(v3)} rounds={len(a)} | v2 rows={len(rows)} rounds={len(b)} | same={same} differ={len(differ)} "
          f"only v3={len(set(a) - set(b))} only v2={len(set(b) - set(a))} {msg if not rows else ''}", flush=True)
    for d in differ[:2]:
        print("    differs", d)
    for k in sorted(set(a) - set(b), key=str)[:2]:
        print("    only v3", k, a[k])
    for k in sorted(set(b) - set(a), key=str)[-2:]:
        print("    only v2", k, b[k])
    time.sleep(0.2)
for code in ("ATG", "BHS"):
    print("not in the stored copy:", code, len(ask("v2/IdpAdmin0Data", Admin0Pcode=code)[0]))
