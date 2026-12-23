"""Short names for places and signals, for rows where the full one would break the line (standard library only).

    PLACE        the few countries whose own name does not fit a table row, by ISO3; every other name is short enough as it is
    signal(...)  a signal's label without what its page already says: the place, the source, and how it is scored
    signals(...) the same for all the signals of one theatre, no two alike
"""
import re
from collections import Counter

PLACE = {"BES": "Caribbean Netherlands", "VCT": "Saint Vincent", "UMI": "US Outlying Islands", "HMD": "Heard and McDonald", "SGS": "South Georgia",
         "IOT": "British Indian Ocean", "ATF": "French Southern Lands", "COD": "DR Congo"}

_SCORED = re.compile(r", (?:\d+-(?:day|month) % change|scored on its change over \d+ days)$")
_PAREN = re.compile(r"\s*\((?:[^()]|\([^()]*\))*\)$")       # the source, or a unit's name, last in the label
_OVER = re.compile(r", (?:summed over|the strongest of|all) .*$")
_CODE = re.compile(r", [A-Z]{2}$")                         # ", IR": a country as the source writes it
_BOX = re.compile(r", [a-z]+ waters$")                     # ", baltic waters"
_LINK = r"(?:, | visible over | performed in | naming | across | over | near | from | out of | in the | in | at | to |: )"
WHOLE = ((re.compile(r"^CrisisWatch rating\b.*"), "CrisisWatch rating"), (re.compile(r"^Pre-force index\b.*"), "Pre-force index"),
         (re.compile(r"^Business jets flying out of .* to other countries\b.*"), "Business jets flying abroad"))


def signal(label, names):
    """'Internet reachability (probed networks), IR (IODA)' -> 'Internet reachability (probed networks)'. names: the names of theatres and
    countries, so that one is only left out where the label adds it on, never where it is what the signal is about ('Israel equity ETF')."""
    for pat, name in WHOLE:
        if pat.match(label):
            return name
    s = _OVER.sub("", _SCORED.sub("", label.split("; ")[0]))
    m = _place(names).search(s)
    s = _PAREN.sub("", s[:m.start()] + s[m.end():] if m else s)
    return _CODE.sub("", _BOX.sub("", s)).strip()


def signals(rows, names):
    """{id: short} for one theatre's [(id, label), ...]. Two signals never share one: they then say what sets them apart, the source of
    each, "by country" for one added up from the theatre's countries, or the label itself."""
    out = {i: signal(label, names) for i, label in rows}
    for how in (_apart, lambda short, label: _PAREN.sub("", label)):
        count = Counter(out.values())
        out = {i: how(out[i], label) if count[out[i]] > 1 else out[i] for i, label in rows}
    return out


def _apart(short, label):
    src = _PAREN.search(label)
    return f"{short}{src[0]}" if src and not src[0].endswith(" today)") else f"{short}, by country"


_built = {}


def _place(names):
    """The pattern for ", Iran", " over Iran" or " from Iran airports", the longest name first; built once for one set of names."""
    key = frozenset(names)
    if key not in _built:
        any_name = "|".join(re.escape(n) for n in sorted(key, key=len, reverse=True))
        _built[key] = re.compile(_LINK + f"(?:{any_name})" + r"(?: region| waters box| waters| airports)?(?=,| \(|$)")
    return _built[key]
