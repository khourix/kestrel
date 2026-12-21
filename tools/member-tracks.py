#!/usr/bin/env python3
"""Writes warwatch/data/member_tracks.json: where a theatre's summed series replaces its theatre-box series (K9, review
6433309298). Standard library only; reads docs/PHASE3_GATE.md, catalog.IODA and warwatch/data/theatres.json.

    python3 tools/member-tracks.py

Rerun it after tools/phase3-gate.py rewrites the gate report. A unit test fails while the committed file and this tool's output
differ.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "warwatch"))
import theatrefrommembers as TFM  # noqa: E402


def current():
    import catalog
    import countries
    import theatres
    with open(TFM.GATE_DOC) as f:
        md = f.read()
    return TFM.build_tracks(md, theatres.load(), catalog.IODA, {r["iso2"]: r["iso3"] for r in countries.load()})


if __name__ == "__main__":
    with open(TFM.TRACKS, "w") as f:
        json.dump(current(), f, indent=1)
        f.write("\n")
    print(f"wrote {os.path.relpath(TFM.TRACKS, ROOT)}")
