"""One-off: how the DTM API answers different ways of asking (the lake's `dtm` source has been empty since 21 December 2026).
Prints counts, field names and dates only. Removed after its run."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

KEY = os.environ["DTM_API_KEY"]
BASE = "https://dtmapi.iom.int/"


def ask(label, path, **q):
    url = BASE + path + ("?" + urllib.parse.urlencode(q) if q else "")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={
                "User-Agent": "kestrel-lake/1.0", "Ocp-Apim-Subscription-Key": KEY}), timeout=60) as r:
            code, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        print(f"{label:44} HTTP {e.code} {e.read()[:160]!r}".replace(KEY, "***"), flush=True)
        return []
    except Exception as e:
        print(f"{label:44} {type(e).__name__} {str(e)[:160]}".replace(KEY, "***"), flush=True)
        return []
    try:
        p = json.loads(body)
    except ValueError:
        print(f"{label:44} HTTP {code}, not JSON, {len(body)} bytes", flush=True)
        return []
    rows = (p.get("result") if isinstance(p, dict) else p) or []
    rest = {k: v for k, v in p.items() if k != "result"} if isinstance(p, dict) else {}
    dates = sorted(str(r.get("reportingDate"))[:10] for r in rows if isinstance(r, dict) and r.get("reportingDate"))
    print(f"{label:44} HTTP {code} rows={len(rows)} {dates[0] + ' to ' + dates[-1] if dates else ''} "
          f"rest={json.dumps(rest)[:200]}".replace(KEY, "***"), flush=True)
    return rows


cs = ask("v3 country-list", "v3/displacement/country-list")
print("  fields:", sorted(cs[0]) if cs else None, "| first three:", json.dumps(cs[:3])[:400])
ops = ask("v3 operation-list", "v3/displacement/operation-list")
print("  first two:", json.dumps(ops[:2])[:400])
for code, name in (("SDN", "Sudan"), ("UKR", "Ukraine"), ("NGA", "Nigeria")):
    ask(f"v3 admin0 {code} as the lake asks", "v3/displacement/admin0", Admin0Pcode=code, FromReportingDate="2023-12-26")
    ask(f"v3 admin0 {code} no date", "v3/displacement/admin0", Admin0Pcode=code)
    ask(f"v3 admin0 {name} by name", "v3/displacement/admin0", CountryName=name)
    ask(f"v3 admin0 {name} by name, dates both", "v3/displacement/admin0", CountryName=name,
        FromReportingDate="2023-12-26", ToReportingDate="2026-12-25")
ask("v3 admin1 SDN no date", "v3/displacement/admin1", Admin0Pcode="SDN")
ask("v3 admin2 SDN 2026", "v3/displacement/admin2", Admin0Pcode="SDN", FromReportingDate="2026-01-01")
ask("v2 CountryList", "v2/CountryList")
ask("v2 IdpAdmin0Data Sudan", "v2/IdpAdmin0Data", CountryName="Sudan")

from dtmapi import DTMApi  # noqa: E402  IOM's own client
api = DTMApi(subscription_key=KEY)
for q in ({"CountryName": "Sudan"}, {"Admin0Pcode": "UKR"}):
    try:
        r = api.get_idp_admin0_data(**q, to_pandas=False)
        print("IOM's own client", q, "rows", len(r if isinstance(r, list) else (r or {}).get("result") or []))
    except Exception as e:
        print("IOM's own client", q, type(e).__name__, str(e)[:160].replace(KEY, "***"))
