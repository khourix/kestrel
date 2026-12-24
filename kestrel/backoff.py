"""Which sources this build leaves alone, because they failed in the builds before it.

A source that is down costs its whole timeout in every build, and again in the retry pass: on 24 December 2026 three dead sources
(PizzINT 402, Energy-Charts 503 for two countries) took 203 s of a 13-minute fetch step that brought nothing back. So the build
keeps a small list of what failed (history/cache/failing.csv: key, first failure, last try, failed builds in a row, last error) and
  - asks a source that failed in the last build once, with no second try in the retry pass;
  - from its second failed build in a row, leaves it alone for one hour, then two, then three, never longer (WAIT_H).
A source left alone is treated exactly as one that failed: its last good copy is shown as stale, and dropped from the score once it
is too old (run.data_age). So a source that comes back is noticed within three hours, and nothing is guessed in between.

Only the build reads or writes the list. The news and slow jobs (KESTREL_LIVE) ask their sources on purpose, on their own clocks.
"""
import datetime as dt

import store

NAME = "failing"
WAIT_H = [0, 1, 2, 3]       # hours left alone after 1, 2, 3 and 4 or more failed builds in a row
FMT = "%Y-%m-%dT%H:%M"


class Ledger:
    def __init__(self, rows=(), now=None):
        self.now = now or dt.datetime.now(dt.timezone.utc)
        self.rows = {}
        for r in rows:
            try:
                key, since, last, n = r[0], r[1], r[2], int(r[3])
                dt.datetime.strptime(since, FMT), dt.datetime.strptime(last, FMT)
            except (IndexError, ValueError):
                continue        # a damaged row only means the source is asked again
            self.rows[key] = [since, last, n, r[4] if len(r) > 4 else ""]
        self.before = dict((k, list(v)) for k, v in self.rows.items())

    def failing(self, key):
        """True when the source failed in the last build that asked it."""
        return key in self.before

    def wait(self, key):
        """Why this source is not asked now ("" = ask it)."""
        r = self.rows.get(key)
        if not r:
            return ""
        since, last, n, why = r
        until = dt.datetime.strptime(last, FMT).replace(tzinfo=dt.timezone.utc) + dt.timedelta(hours=WAIT_H[min(n, len(WAIT_H)) - 1])
        # builds start a few minutes either side of the half hour, so one due in the next five minutes is asked now
        if n < 1 or self.now >= until - dt.timedelta(minutes=5):
            return ""
        return f"not asked: down since {since.replace('T', ' ')} UTC, next try after {until:%H:%M}. {why}".strip()

    def failed(self, key, why=""):
        """Counts one failed build, however many times this build tried."""
        old = self.before.get(key)
        why = " ".join(str(why).split())[:120]
        t = self.now.strftime(FMT)
        self.rows[key] = [old[0] if old else t, t, (old[2] if old else 0) + 1, why]

    def ok(self, key):
        self.rows.pop(key, None)

    def save(self):
        if self.rows != self.before:
            store.cache_rows_save(NAME, [[k] + [str(x) for x in v] for k, v in sorted(self.rows.items())])


_NOW = [None]


def start(now=None):
    """Read the list for this build."""
    _NOW[0] = Ledger(store.cache_rows(NAME), now)
    return _NOW[0]


def current():
    """This build's list; read now if the build has not started one."""
    return _NOW[0] or start()
