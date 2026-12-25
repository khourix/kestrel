#!/usr/bin/env python3
"""The phase 4 gate (docs/PER_COUNTRY.md): seven days inside every budget, and no call-per-place feed left in the build.
Standard library; reads the repository, and GitHub's list of workflow runs (through `gh api`, or GITHUB_TOKEN), and writes
one report.

    python3 tools/phase4-gate.py [--days 7] [--out docs/PHASE4_GATE.md]

The test, written down on 19 December 2026 before the first run:

  1. No call per place in the build. No series the build fetches itself (catalog.SERIES, not filled by another job) calls a
     source once per country or theatre: none of PER_PLACE's fetchers is in its fetch function or a function it closes
     over, unless the series has moved to a record and only falls back to the call until that record is whole (ACLED's:
     countryacled.complete). A feed downloaded once for the whole world and cut by box (UCDP, the State Department's advice,
     military aircraft), a sea lane (Global Fishing Watch, PortWatch's chokepoints) and a market or ticker are not calls per
     place. The news job's Google News theatre searches are outside the build and move with the theatre sums (phase 5c);
     the report lists them.
  2. Seven days inside every budget: each of the last `--days` whole UTC days, from the first day the budget ledger holds
     (kestrel/history/budget.csv, which the build writes from the day this tool merged), has
       - no row in the ledger for a build (a host past its 8 minutes, the first pass past 40 minutes, a series past 180 s,
         retries left because the 30-minute fetch budget or the 4-minute retry budget was spent);
       - no run of JOBS (pull requests' trial runs left out) with a job that GitHub stopped at its time limit (it ran to
         within a minute of timeout-minutes and did not succeed);
       - no lake source that ran past its own limit (lake/health.json at any commit that day: an error "took longer than").
     A run that failed for another reason (a source down, a test) is listed but is not a budget overrun. The rotation's
     feeds stop at their own call and minute budgets by design, so their budget is the job's time limit.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "kestrel"))

REPO = os.environ.get("GITHUB_REPOSITORY", "khourix/kestrel")
PER_PLACE = {"fetch_ioda", "fetch_ooni", "fetch_fcdo", "fetch_portwatch_ports", "fetch_hapi_events", "fetch_gnews", "fetch_radar",
             "firms_counts"}   # firms_counts: one FIRMS area call per theatre box (added 20 Dec 2026; it was missed on the 19th)
JOBS = ("kestrel.yml", "country-rotate.yml", "lake.yml", "imagery.yml", "nightlights-daily.yml", "adsb-daily.yml",
        "news.yml", "slow.yml")
LEDGER = os.path.join(ROOT, "kestrel", "history", "budget.csv")


def names(fn, seen=None):
    """The global names a function and the functions it closes over use."""
    seen = set() if seen is None else seen
    if id(fn) in seen or not hasattr(fn, "__code__"):
        return set()
    seen.add(id(fn))
    out = set(fn.__code__.co_names)
    for cell in fn.__closure__ or ():
        try:
            v = cell.cell_contents
        except ValueError:
            continue
        if callable(v):
            out |= names(v, seen)
    return out


def per_place():
    """-> (build series still calling per place, build series that call only until their record is whole, news-job series)."""
    import catalog as C
    import countryacled as A
    whole = A.complete(A.read())
    calling, fallback, news = [], [], []
    for s in C.SERIES:
        hit = sorted(names(s["fetch"]) & PER_PLACE)
        if not hit:
            continue
        if s.get("cached"):
            news.append((s["id"], hit))
        elif s["id"].startswith("acled_"):
            (fallback if whole else calling).append((s["id"], hit))
        else:
            calling.append((s["id"], hit))
    return calling, fallback, news, whole


def api(path):
    """GitHub's REST API: `gh api` when it is there, else urllib with GITHUB_TOKEN."""
    try:
        out = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=120)
        if out.returncode == 0:
            return json.loads(out.stdout)
    except (OSError, subprocess.TimeoutExpired):
        pass
    req = urllib.request.Request("https://api.github.com/" + path, headers={"Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def timeout_min(job):
    """The largest timeout-minutes in a workflow file (its main job's)."""
    with open(os.path.join(ROOT, ".github", "workflows", job)) as f:
        return max((int(m) for m in re.findall(r"timeout-minutes:\s*(\d+)", f.read())), default=360)


def _t(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def runs(job, since):
    """The runs of a workflow created on or after `since` (a date), leaving out pull requests' trial runs:
    [(day, minutes, conclusion, url, id)]."""
    out = []
    for page in range(1, 20):
        p = api(f"repos/{REPO}/actions/workflows/{job}/runs?created=%3E%3D{since.isoformat()}&per_page=100&page={page}")
        rs = p.get("workflow_runs") or []
        for r in rs:
            if r.get("status") != "completed" or r.get("event") == "pull_request":
                continue
            start = _t(r.get("run_started_at") or r["created_at"])
            out.append((start.date().isoformat(), (_t(r["updated_at"]) - start).total_seconds() / 60, r.get("conclusion"),
                        r["html_url"], r["id"]))
        if len(rs) < 100:
            break
    return out


def at_limit(run_id, limit):
    """Minutes of the run's longest job that ran into `limit` (a job GitHub stopped within a minute of timeout-minutes), or None.
    A run is longer than its jobs (the deploy follows the build), so the run's own length is only the cue to look."""
    for j in (api(f"repos/{REPO}/actions/runs/{run_id}/jobs?per_page=100").get("jobs") or []):
        if not (j.get("started_at") and j.get("completed_at")):
            continue
        mins = (_t(j["completed_at"]) - _t(j["started_at"])).total_seconds() / 60
        if mins >= limit - 1 and j.get("conclusion") in ("cancelled", "failure", "timed_out"):
            return mins
    return None


def ledger(days):
    """history/budget.csv -> ({day: [rows]}, first day it holds or None)."""
    by, first = {}, None
    try:
        with open(LEDGER, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("at", "")[:4].isdigit():
                    first = min(first or r["at"][:10], r["at"][:10])
                    if r["at"][:10] in days and r.get("job") == "build":
                        by.setdefault(r["at"][:10], []).append(r)
    except OSError:
        pass
    return by, first


def lake_overruns(days):
    """{day: {source}} whose lake run took longer than its limit, from lake/health.json at each commit of those days."""
    out = {}
    log = subprocess.run(["git", "-C", ROOT, "log", f"--since={min(days)}T00:00:00Z", "--format=%H %cI", "--", "lake/health.json"],
                         capture_output=True, text=True).stdout.split("\n")
    for line in filter(None, log):
        sha, when = line.split(" ", 1)
        day = dt.datetime.fromisoformat(when).astimezone(dt.timezone.utc).date().isoformat()
        if day not in days:
            continue
        try:
            h = json.loads(subprocess.run(["git", "-C", ROOT, "show", f"{sha}:lake/health.json"], capture_output=True, text=True).stdout)
        except ValueError:
            continue
        for name, v in (h or {}).items():
            if isinstance(v, dict) and "took longer than" in str(v.get("error") or ""):
                out.setdefault(day, set()).add(name)
    return out


def report(n_days, today=None, out=None):
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days = [(today - dt.timedelta(days=k)).isoformat() for k in range(n_days, 0, -1)]
    calling, fallback, news, whole = per_place()
    by, first = ledger(set(days))
    lake = lake_overruns(set(days))
    limits = {j: timeout_min(j) for j in JOBS}
    hit, failed, counts = {}, {}, {}
    for j in JOBS:
        for day, mins, concl, url, rid in runs(j, dt.date.fromisoformat(days[0])):
            if day not in days:
                continue
            counts[(j, day)] = counts.get((j, day), 0) + 1
            stopped = at_limit(rid, limits[j]) if mins >= limits[j] - 1 else None
            if stopped:
                hit.setdefault(day, []).append((j, stopped, url))
            elif concl not in ("success", "skipped", "cancelled"):
                failed.setdefault(day, []).append((j, concl, url))
    covered = [d for d in days if first and d >= first]
    bad = [d for d in covered if by.get(d) or hit.get(d) or lake.get(d)]
    part1 = not calling
    part2 = len(covered) == n_days and not bad
    L = [f"# The phase 4 gate, {today.isoformat()}", "",
         "Written by `tools/phase4-gate.py`; the test is in its docstring, written down before the first run. "
         "Two parts: no call per place left in the build, and seven whole days inside every budget.", "",
         f"**Verdict: {'passes' if part1 and part2 else 'does not pass yet'}.** "
         f"Part 1 {'passes' if part1 else 'fails'}; part 2 {'passes' if part2 else ('fails' if bad else 'is waiting for days')} "
         f"({len(covered) - len(bad)} of {n_days} days inside every budget"
         + (f", the ledger starts {first}" if first else ", no ledger yet") + ").", "",
         "## 1. Calls per place in the build", ""]
    if calling:
        groups = {}
        for i, h in calling:
            groups.setdefault(", ".join(h), []).append(i)
        L += ["| Calls | Series |", "|---|---|"] + [f"| {h} | {len(ids)}: {', '.join(ids[:3])}{'...' if len(ids) > 3 else ''} |"
                                                  for h, ids in sorted(groups.items())] + [""]
        if any(i.startswith("acled_") for i, _ in calling):
            import countryacled as A
            rec = A.read()
            L += [("ACLED's series switch to the country record once it runs whole from " + A.FIRST + ": "
                   + (f"it holds {len(rec)} months, from {min(rec)}." if rec else "it is empty.")), ""]
    else:
        L += ["None." + (" ACLED's series read the country record (it runs whole from January 1997)." if whole else ""), ""]
    if fallback:
        L += [f"{len(fallback)} ACLED series call HDX HAPI only until the record is whole; it is whole now.", ""]
    if news:
        L += [f"Outside the build, the news job still searches once per theatre for {len(news)} series "
              f"({', '.join(i for i, _ in news[:4])}{'...' if len(news) > 4 else ''}): they move with the theatre sums, phase 5c.", ""]
    L += ["## 2. Budgets, day by day", "", "| Day | Build ledger | Runs at their time limit | Lake sources past their limit | Other failures |",
          "|---|---|---|---|---|"]
    for d in days:
        led = ("; ".join(f"{r['budget']} {r['what']} ({r['series'].count(' ') + 1 if r['series'] else 0} series)" for r in by.get(d, []))
               or "none") if d in covered else "no ledger yet"
        hl = "; ".join(f"[{j} {m:.0f} min]({u})" for j, m, u in hit.get(d, [])) or "none"
        lk = ", ".join(sorted(lake.get(d, ()))) or "none"
        fl = "; ".join(f"[{j} {c}]({u})" for j, c, u in failed.get(d, [])) or "none"
        L.append(f"| {d} | {led} | {hl} | {lk} | {fl} |")
    L += ["", "Runs a day, pull requests' trial runs left out: " + ", ".join(f"{j} {round(sum(counts.get((j, d), 0) for d in days) / len(days), 1)}"
                                       for j in JOBS) + f" (time limits: {', '.join(f'{j} {m} min' for j, m in limits.items())}).", ""]
    text = "\n".join(L)
    if out:
        with open(out, "w") as f:
            f.write(text)
    return text, part1 and part2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "PHASE4_GATE.md"))
    a = ap.parse_args()
    text, ok = report(a.days, out=a.out)
    print(text.split("\n")[4])


if __name__ == "__main__":
    main()
