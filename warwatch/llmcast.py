"""The LLM forecaster, forward only (prediction study, recommendation 4; accuracy proposal P2). Standard library only.

    python3 warwatch/llmcast.py            # one forecast per theatre for today -> forward/log_llm.csv
    python3 warwatch/llmcast.py --dry-run  # fetch the headlines and print the prompts, call no model

Once a day, for each theatre, an LLM is asked the page's own question: will a qualifying event (docs/EVENTS.md) happen within 30
days? It reads the last 14 days of headlines that WarWatch gathers itself, never a live web search by the model, so what it read is
logged and repeatable: Google News (the event desk's queries in eventdesk.py), GDELT's article search (no key) and Brave's news
search (BRAVE_API_KEY, free tier), merged and de-duplicated, each headline keeping its source. They go to forward/llm_news/, one
file a day. It also gets the codebook, the theatre's base rate and its last three listed events, but never the
model's probability, so the two stay independent and can be pooled later. It answers with the signs it sees (each citing a
headline) and a probability. Answers go to a hash-chained record in the same format as the other shadow records, scored by
forward_score.py under the same forward gates. It never touches the page.

Providers, tried in order, the first that answers kept for the whole day (its exact version goes to the record):
    opencode  DeepSeek V4.1 Flash on OpenCode Go   secret OPENCODE_API_KEY (llm.py)
    gemini    Gemini free tier, without search     secret GEMINI_API_KEY

An LLM forecast cannot be backtested honestly (the model knows what happened), so only this forward record counts.
"""
import argparse
import datetime as dt
import gzip
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C  # noqa: E402
import eventdesk  # noqa: E402
import llm  # noqa: E402
import model  # noqa: E402

FORWARD_LLM = os.path.join(model.ROOT, "forward", "log_llm.csv")
NOTES = os.path.join(model.ROOT, "forward", "llm_notes")      # the model's short reasoning and sources, one file a month, for review
NEWS = os.path.join(model.ROOT, "forward", "llm_news")       # the headlines each day's forecasts read, one gzip file a day
# GDELT refuses GitHub's servers (429 on every call), so the home runner (khourix/warwatch-collect, workflow gdelt-news) runs
# `llmcast.py --gdelt-out` each morning and pushes the day's file here; the forecast reads it, and asks GDELT itself only without it.
GDELT_COLLECTED = os.path.join(model.ROOT, "forward", "llm_gdelt")
PROVIDERS = [x for x in os.environ.get("LLMCAST_PROVIDERS", "").split(",") if x] or ["opencode", "gemini"]
NEWS_DAYS = 14
GDELT_DOC = "https://api.gdeltproject.org/api/v2/doc/doc"
BRAVE = "https://api.search.brave.com/res/v1/news/search"
PER_SOURCE = 60      # most headlines kept from GDELT and from Brave for one theatre; Google News keeps the event desk's cap
P_MIN, P_MAX = 0.005, 0.95
NOTE_CHARS = 600
MAX_SIGNS = 6

CODEBOOK = """A qualifying event is one of:
- onset: a war onset, or a major new ground offensive by a state;
- strike: a wave of state strikes on another state's territory, or a missile or drone exchange between states;
- maritime: an attack on commercial or naval shipping, or a blockade;
- exercise: a named, large-scale military exercise or drill around a contested border or strait, run by the state that disputes it;
- other: a coup with fighting, or organised armed force used across or within a border in a way that changes the theatre's risk.
Not events: diplomacy, sanctions, leadership changes without fighting, territory changes without new fighting, and the continuation of
an operation already under way. A new event must be a distinct new escalation, not more of what is already happening."""


def _question(t, today):
    th = C.THEATRES[t]
    end = today + dt.timedelta(days=29)
    if t in C.SUBTHEATRES:
        where = (f"{th['name']} (a country that may be drawn into a neighbouring war): will {th['name']} be struck, or used to strike, "
                 f"in a qualifying event")
    else:
        where = f"the {th['name']} theatre ({', '.join(th['countries'])}): will a qualifying event happen there"
    return where + f" between {today.isoformat()} and {end.isoformat()} inclusive?"


def prompt(t, today, base, recent, heads=()):
    """The question for one theatre. base: the theatre's historical share of 30-day windows with an event (2018 on); recent: [(date, text)];
    heads: [{d, src, t}] the last NEWS_DAYS days of headlines, numbered from 1 in the prompt."""
    ctx = C.CONTEXT.get(t, ("", ""))[0]
    past = "\n".join(f"- {d.isoformat()}: {s}" for d, s in recent) or "- none on record since 2018"
    news = "\n".join(f"[{i}] {h['d']} {h['src']}: {h['t']}" for i, h in enumerate(heads, 1)) or "(no headlines were found)"
    return f"""You are a careful geopolitical forecaster. Today is {today.isoformat()}.

Question. For {_question(t, today)}

{CODEBOOK}

Reference points:
- Since 2018, {base:.0%} of 30-day windows in this theatre contained a qualifying event (the base rate).
- {('Current situation: ' + ctx + '.') if ctx else 'No war is marked as under way in this theatre.'}
- The most recent qualifying events on record here:
{past}

Headlines from the last {NEWS_DAYS} days (Google News, GDELT and Brave, searched for this theatre; your only news, so do not assume events they do not show):
{news}

Weigh concrete signs (troop movements, mobilisation, evacuations, ultimatums, airspace or maritime warnings, leaders' threats with
dates, recent strikes) against the base rate; most 30-day windows contain no event. Write at most 120 words of reasoning. Then list
up to {MAX_SIGNS} such signs, one per line, each in the form
SIGN: <the sign, in a few words> [<number of the headline it rests on>]
and end with one line exactly in the form
PROBABILITY: <a number between 0 and 1>"""


def signs(text, n_heads):
    """[(sign, headline number)] from 'SIGN: ... [n]' lines; a sign that cites no headline in the list is dropped."""
    out = []
    for txt, i in re.findall(r"^\W*SIGN\s*:\s*(.+?)\s*\[(\d+)\]\s*$", text or "", flags=re.I | re.M):
        if 1 <= int(i) <= n_heads and len(out) < MAX_SIGNS:
            out.append((txt.strip().strip("*").strip(), int(i)))
    return out


def parse(text):
    """The last 'PROBABILITY: x' in the answer, as a probability (a percentage is read as one), clipped to [P_MIN, P_MAX]. None if absent."""
    hits = re.findall(r"PROBABILITY\s*[:=]\s*\**\s*([0-9]*\.?[0-9]+)\s*(%?)", text or "", flags=re.I)
    if not hits:
        return None
    v, pct = hits[-1]
    p = float(v) / (100 if pct or float(v) > 1 else 1)
    return None if not 0 <= p <= 1 else min(P_MAX, max(P_MIN, p))


def recent_events(t, today, n=3, path=None):
    import csv
    out = []
    try:
        with open(path or os.path.join(model.DATA, "events.csv"), newline="") as f:
            for r in csv.DictReader(f):
                d = dt.date.fromisoformat(r["date"])
                if d < today and (r["theatre"] == t or t in C.sites(r.get("site_theatre"))):
                    out.append((d, f"{r['type']}: {r['description']}"))
    except OSError:
        pass
    return sorted(out)[-n:]


def _terms(t):
    return [p for p in eventdesk.PLACES[t]]


def _get_json(url, body=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET",
                                 headers={"User-Agent": llm.UA, **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8", "replace")
    try:
        return json.loads(text or "{}")
    except ValueError:
        raise ValueError("not JSON: " + " ".join(text.split())[:200]) from None     # GDELT answers a query it refuses in plain text


def gdelt(t, start, end, get=_get_json):
    """GDELT's article search (DOC 2.0, no key): English articles naming the theatre's places with an action word, newest first."""
    # Short on purpose: GDELT refuses long OR lists in plain text, then answers 429 for a while.
    q = f"({' OR '.join(_terms(t))}) (strike OR attack OR missile OR troops OR military) sourcelang:english"
    if len(_terms(t)) == 1:
        q = q.replace(f"({_terms(t)[0]})", _terms(t)[0], 1)    # GDELT refuses parentheses around a single term
    url = GDELT_DOC + "?" + urllib.parse.urlencode({"query": q, "mode": "artlist", "format": "json", "maxrecords": 250, "sort": "datedesc",
                                                     "startdatetime": start.strftime("%Y%m%d000000"), "enddatetime": end.strftime("%Y%m%d235959")})
    out = []
    for a in (get(url) or {}).get("articles", []):
        try:
            d = dt.datetime.strptime(a.get("seendate", "")[:8], "%Y%m%d").date()
        except ValueError:
            continue
        if a.get("title") and start <= d <= end:
            out.append({"d": d.isoformat(), "src": a.get("domain") or "GDELT", "t": " ".join(a["title"].split()), "u": a.get("url", ""), "via": "gdelt"})
    return out


def brave(t, start, end, key, get=_get_json):
    """Brave news search (BRAVE_API_KEY; one search per theatre a day, about 520 a month): one query for the theatre's places."""
    q = f"({' OR '.join(_terms(t))}) (strike OR attack OR troops OR missile OR military)"
    url = BRAVE + "?" + urllib.parse.urlencode({"q": q, "count": 20, "search_lang": "en", "freshness": f"{start.isoformat()}to{end.isoformat()}"})
    r = get(url, None, {"X-Subscription-Token": key, "Accept": "application/json"})
    out = []
    for a in (r or {}).get("results", []):
        d = _date(a.get("page_age"))
        if a.get("title") and (d is None or start <= d <= end):
            host = (a.get("meta_url") or {}).get("hostname") or urllib.parse.urlparse(a.get("url", "")).netloc
            out.append({"d": (d or end).isoformat(), "src": host.removeprefix("www.") or "Brave", "t": " ".join(html.unescape(a["title"]).split()),
                        "u": a.get("url", ""), "via": "brave"})
    return out


def _date(v):
    if not v:
        return None
    for f in ("%Y-%m-%d", "%a, %d %b %Y"):            # ISO (Brave's page_age) or RFC 2822
        try:
            return dt.datetime.strptime(v[:16] if "," in v else v[:10], f).date()
        except ValueError:
            continue
    return None


def collected_gdelt(today, root=GDELT_COLLECTED):
    """{theatre: [headline]} from the home runner's file for today, or None when it has not arrived."""
    path = os.path.join(root, today.strftime("%Y-%m"), today.isoformat() + ".json.gz")
    try:
        with gzip.open(path, "rt") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def gdelt_out(today, path, get=_get_json, sleep=time.sleep, budget=40 * 60, clock=time.monotonic):
    """The home runner's job: GDELT headlines for every theatre for today's window, written to path. -> theatres with headlines.
    GDELT throttles hard (429 well beyond its stated one request per 5 s), so calls are spaced 20 s and retried after 60 and 120 s;
    after `budget` seconds the file is written with what has arrived, so a slow day still delivers part of it."""
    start, end = today - dt.timedelta(days=NEWS_DAYS), today - dt.timedelta(days=1)
    out, empty, t0 = {}, 0, clock()
    for t in model.TH:
        if clock() - t0 > budget:
            print(f"time budget spent: writing {sum(1 for v in out.values() if v)} theatres", flush=True)
            break
        for attempt in range(3):
            try:
                out[t] = gdelt(t, start, end, get)[:PER_SOURCE]
                break
            except Exception as e:  # noqa: BLE001
                print(f"{t}: GDELT failed: {str(e)[:220]}", flush=True)
                if attempt < 2:
                    sleep(60 * (attempt + 1))
        print(f"{t:12} {len(out.get(t, []))} headlines", flush=True)
        empty = 0 if out.get(t) else empty + 1
        if empty == 3 and not any(out.values()):
            print("GDELT answered nothing for three theatres in a row: stopping", flush=True)
            break
        sleep(20)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return sum(1 for v in out.values() if v)


def headlines(t, today, fetch=eventdesk.fetch_news, get=_get_json, sleep=time.sleep, collected=None):
    """The last NEWS_DAYS days of headlines for a theatre from Google News (the event desk's queries), GDELT and, with BRAVE_API_KEY,
    Brave: merged, a headline seen twice kept once, GDELT and Brave in full and Google News filling the rest up to eventdesk.MAX_HEADLINES.
    A source that fails is left out and named in the log; the others still count."""
    start, end = today - dt.timedelta(days=NEWS_DAYS), today - dt.timedelta(days=1)
    google, other = [], []
    try:
        google = [dict(h, via="google") for h in fetch(t, start, end)]
    except Exception as e:  # noqa: BLE001
        print(f"{t}: Google News failed: {str(e)[:120]}", flush=True)
    if collected is not None and t in collected:
        other += [dict(h, via="gdelt") for h in collected[t]][:PER_SOURCE]
    else:
        try:
            other += gdelt(t, start, end, get)[:PER_SOURCE]
            sleep(5)                                       # GDELT asks for one request every 5 seconds
        except Exception as e:  # noqa: BLE001
            print(f"{t}: GDELT failed: {str(e)[:120]}", flush=True)
    key = os.environ.get("BRAVE_API_KEY", "").strip()
    if key:
        try:
            other += brave(t, start, end, key, get)[:PER_SOURCE]
            sleep(1.1)                                     # Brave's free plan allows one request a second
        except Exception as e:  # noqa: BLE001
            print(f"{t}: Brave failed: {str(e)[:120]}", flush=True)
    seen, kept = set(), []
    for h in other + google:                               # GDELT and Brave first, so Google News (the largest) cannot crowd them out
        k = re.sub(r"\W+", " ", h["t"].lower()).strip()[:90]
        if k and k not in seen:
            seen.add(k)
            kept.append(h)
    extra = [h for h in kept if h["via"] != "google"]
    return sorted(extra + eventdesk.cap([h for h in kept if h["via"] == "google"], eventdesk.MAX_HEADLINES - len(extra)), key=lambda h: h["d"])


def forecast(today=None, ask=llm.ask, fetch=eventdesk.fetch_news, providers=None, log_path=None, notes=NOTES, news_root=NEWS,
             sleep=time.sleep, get=_get_json, gdelt_root=GDELT_COLLECTED):
    """Asks once per theatre and appends today's rows. -> rows appended (0 when nothing answered, None when today is already logged).
    A provider that has no key, refuses or runs out of quota is dropped for the day and the next one is tried."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    log_path = log_path or FORWARD_LLM
    ok, _, old = model.forward_verify(log_path)
    if not ok:
        raise SystemExit(f"{log_path}: hash chain broken; not appending")
    if old and old[-1]["date"] >= today.isoformat():
        return None
    m = model.load()
    live = [p for p in (providers or PROVIDERS) if llm.key_for(p)]
    if not live:
        print("no LLM key is set (OPENCODE_API_KEY or GEMINI_API_KEY): no forecast today", flush=True)
        return 0
    per, info, read = {}, [], {}
    collected = collected_gdelt(today, gdelt_root) if gdelt_root else None
    print("GDELT: " + ("the home runner's file for today" if collected is not None else "no home-runner file today, asking GDELT directly"), flush=True)
    for t in model.TH:
        heads = headlines(t, today, fetch, get, sleep, collected)
        read[t] = [{"d": h["d"], "src": h["src"], "t": h["t"], "via": h.get("via", "")} for h in heads]
        text = prompt(t, today, m["base"].get(t, m["pooled_base"]), recent_events(t, today), heads)
        got = None
        while live and not got:
            for attempt in range(3):            # a slow or overloaded reply is tried again on the same provider, so a day keeps one model
                try:
                    got = ask(text, live[0])
                    break
                except llm.DailyLimit as e:
                    print(f"{t}: {live[0]} is out of quota for today ({str(e)[:120]})", flush=True)
                    break
                except urllib.error.HTTPError as e:
                    print(f"{t}: {live[0]} answered {e.code}: {_reason(e)}", flush=True)
                    if e.code < 500:
                        break
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    print(f"{t}: {live[0]} failed: {str(e)[:120]}", flush=True)
                except (ValueError, RuntimeError) as e:
                    print(f"{t}: {live[0]} failed: {str(e)[:120]}", flush=True)
                    break
                sleep(20 * (attempt + 1))
            if not got:
                live.pop(0)                      # refused for the day: the next provider takes over (the record names each row's model)
        if not got:
            print("every provider refused: stopping for today", flush=True)
            break
        sleep(llm.PROVIDERS[live[0]]["pause"])
        out, version = got
        p = parse(out)
        sg = signs(out, len(heads))
        vias = {v: sum(h.get("via") == v for h in heads) for v in ("google", "gdelt", "brave")}
        print(f"{t:12} p={p} {version} headlines={len(heads)} {vias} signs={len(sg)}", flush=True)
        if p is None:
            continue
        per[t] = {"p": p, "version": version + "+news"}
        info.append({"date": today.isoformat(), "theatre": t, "p": p, "model": per[t]["version"], "headlines": len(heads), "via": vias,
                     "signs": [{"sign": x, "headline": heads[i - 1]["t"], "src": heads[i - 1]["src"], "d": heads[i - 1]["d"]} for x, i in sg],
                     "why": re.split(r"^\W*SIGN\s*:", out.strip(), maxsplit=1, flags=re.I | re.M)[0].strip()[-NOTE_CHARS:]})
    n = _append(per, m, today, log_path, info, notes)
    if n and news_root:
        os.makedirs(os.path.join(news_root, today.strftime("%Y-%m")), exist_ok=True)
        with gzip.open(os.path.join(news_root, today.strftime("%Y-%m"), today.isoformat() + ".json.gz"), "wt") as f:
            json.dump({t: read[t] for t in per}, f, ensure_ascii=False, separators=(",", ":"))
    return n


def _reason(e):
    """The API's own error message (it names the quota or the missing model; it never contains the key)."""
    try:
        body = json.loads(e.read().decode("utf-8", "replace"))
        err = body.get("error")
        return " ".join(str(err.get("message") if isinstance(err, dict) else err or body).split())[:300]
    except Exception:
        return ""


def _append(per, m, today, path, info, notes):
    if not per:
        return 0
    rows = []
    for t, v in per.items():
        p, base = v["p"], m["base"].get(t, m["pooled_base"])
        rows.append({"date": today.isoformat(), "theatre": t, "p": f"{p:.5f}", "lo": f"{p:.5f}", "hi": f"{p:.5f}", "raw": f"{p:.5f}",
                     "base": f"{base:.5f}", "level": model.level_of(p, m["bands"]), "composite_level": "", "p_market": "", "active": 0,
                     "model": "llm-" + v["version"]})
    tops = [t for t in model.TH if t not in C.SUBTHEATRES]
    if all(t in per for t in tops):       # the any-theatre row only when every theatre answered, else it would read low
        g = model.global_view(m, per)
        rows.append({"date": today.isoformat(), "theatre": "_any", "p": f"{g['p_any']:.5f}", "lo": "", "hi": "", "raw": "", "base": f"{g['clim']:.5f}",
                     "level": g["level"], "composite_level": "", "p_market": "", "active": 0, "model": rows[0]["model"]})
    import csv
    ok, _, old = model.forward_verify(path)
    prev = old[-1]["hash"] if old else "0" * 64
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, model.FIELDS)
        if not old:
            w.writeheader()
        for r in rows:
            r["prev_hash"] = prev
            r["hash"] = prev = model._digest(prev, r)
            w.writerow(r)
    if notes:
        os.makedirs(notes, exist_ok=True)
        with open(os.path.join(notes, today.strftime("%Y-%m") + ".jsonl"), "a") as f:
            for x in info:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return len(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--gdelt-out", metavar="PATH", help="fetch today's GDELT headlines for every theatre into PATH (the home runner)")
    a = ap.parse_args(argv)
    today = dt.datetime.now(dt.timezone.utc).date()
    if a.gdelt_out:
        n = gdelt_out(today, a.gdelt_out)
        print(f"GDELT: {n} of {len(model.TH)} theatres have headlines")
        return 0 if n else 1
    if a.dry_run:
        m = model.load()
        for t in model.TH:
            print(f"--- {t}\n" + prompt(t, today, m["base"].get(t, m["pooled_base"]), recent_events(t, today), headlines(t, today)))
        return 0
    n = forecast()
    if n is None:
        print("LLM shadow record: today is already logged")
        return 0
    print("LLM shadow record: appended", n, "rows")
    return 0 if n else 1            # nothing answered: fail, so the run shows red


if __name__ == "__main__":
    sys.exit(main())
