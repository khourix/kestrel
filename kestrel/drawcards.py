"""Draws the share cards (site/og-card-<name>.html -> site/og/<name>.jpg) with headless Chrome, in the build workflow.

    python3 kestrel/drawcards.py site og-drawn 2026-12-24-2

There are about 120 cards, and drawing them one after another took 56 to 92 s of every build. So every card is drawn once per
six-hour slot (the last argument), and between slots only the ones whose words changed: a new level, headline or count is on the
card in the very next build, while a card whose globe or time alone moved waits for the next slot. Each card prints when it was drawn.
The second argument is the folder the workflow keeps in its cache: the cards drawn in this slot, and drawn.json with their words.
A card that cannot be drawn is left out, and its page falls back to og.jpg (pages.py).
"""
import concurrent.futures
import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

CHROME = os.environ.get("KESTREL_CHROME", "google-chrome")
LIMIT_S = 60
WORKERS = 4     # GitHub's runner has four cores
STAMP = re.compile(r"\d{1,2} [A-Z][a-z]{2} \d{4} · \d{2}:\d{2} UTC")     # share._when


def words(page, fonts=()):
    """What a card says of its own place: not its drawing, the other theatres' labels on the globe, its style or the time it was
    made. fonts: the font files in place, so a card drawn in system fonts is drawn again once they are there. -> a fingerprint."""
    body = page[page.index("<body>"):] if "<body>" in page else page
    body = re.sub(r'<div class="chip.*?</div>', " ", re.sub(r"<svg.*?</svg>", " ", body, flags=re.S), flags=re.S)
    text = STAMP.sub("", html.unescape(re.sub(r"<[^>]+>", " ", body)))
    return hashlib.sha256(" ".join(text.split() + sorted(fonts)).encode()).hexdigest()[:16]


def shoot(src, dst):
    """One screenshot. Each Chrome gets its own profile, so several can run side by side. -> True when the file is there."""
    profile = tempfile.mkdtemp()
    try:
        subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--force-device-scale-factor=1", f"--user-data-dir={profile}", "--window-size=1200,630", f"--screenshot={dst}",
                        "file://" + os.path.abspath(src)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=LIMIT_S)
    except (subprocess.TimeoutExpired, OSError):
        pass
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    return os.path.exists(dst) and os.path.getsize(dst) > 0


def draw(site, kept, slot, shoot=shoot):
    """-> (cards drawn, cards reused, names that failed)."""
    out = os.path.join(site, "og")
    os.makedirs(out, exist_ok=True)
    os.makedirs(kept, exist_ok=True)
    try:
        with open(os.path.join(kept, "drawn.json"), encoding="utf-8") as f:
            book = json.load(f)
        old = dict(book["cards"]) if book.get("slot") == slot else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        old = {}
    fonts_in = os.path.join(site, "og-fonts")
    fonts = os.listdir(fonts_in) if os.path.isdir(fonts_in) else []
    now, todo = {}, []
    for src in sorted(glob.glob(os.path.join(glob.escape(site), "og-card-*.html"))):
        name = os.path.basename(src)[len("og-card-"):-len(".html")]
        with open(src, encoding="utf-8") as f:
            w = words(f.read(), fonts)
        jpg = os.path.join(kept, name + ".jpg")
        if old.get(name) == w and os.path.exists(jpg) and os.path.getsize(jpg) > 0:
            now[name] = w
        else:
            todo.append((name, w, os.path.abspath(src), os.path.abspath(jpg)))

    def one(job):
        name, w, src, jpg = job
        fresh = jpg[:-4] + ".new.jpg"       # drawn beside the old one, so a card cut off half way is never taken for whole
        if os.path.exists(fresh):
            os.remove(fresh)
        if not shoot(src, fresh):
            return name, None
        os.replace(fresh, jpg)
        return name, w
    failed = []
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for name, w in pool.map(one, todo):
            if w:
                now[name] = w
            else:
                failed.append(name)
    reused = len(now) + len(failed) - len(todo)
    for name in now:
        shutil.copyfile(os.path.join(kept, name + ".jpg"), os.path.join(out, name + ".jpg"))
    for f in os.listdir(kept):      # a place that no longer has a card
        if f.endswith(".jpg") and f[:-4] not in now:
            os.remove(os.path.join(kept, f))
    with open(os.path.join(kept, "drawn.json"), "w", encoding="utf-8") as f:
        json.dump({"slot": slot, "cards": now}, f, sort_keys=True)
    return len(todo) - len(failed), reused, failed


if __name__ == "__main__":
    t = time.monotonic()
    drawn, reused, failed = draw(*sys.argv[1:4])
    print(f"share cards: {drawn} drawn, {reused} reused, {len(failed)} failed{' (' + ', '.join(failed[:8]) + ')' if failed else ''}, {time.monotonic() - t:.0f} s")
