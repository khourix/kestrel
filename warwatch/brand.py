"""The app's name, its one-line description and its address, in one place (KESTREL_SPEC.md, section 11.1). Standard library
only. Every reader string the engine writes that names the app (page titles, link previews, the feed's title, share cards,
badges, the country pages' sight lines) reads NAME from here, so the rename (K10) changes these lines and nothing else.
web/src/data/brand.ts holds the same two words for the app; test_lead.py checks they agree.

What keeps the old name is not reader text and never reads this module: the repos, the Python package, the data contract's
schema id (warwatch/v1), the warwatch-bot account, workflow names, the lake's names and the localStorage keys (section 11.6).
"""
NAME = "WarWatch"
DESCRIPTION = "Early warning for 17 war theatres, from public signals"
SITE = "khourix.github.io/warwatch"   # host and path, no scheme: the share cards print it; moved here from share.py
URL = f"https://{SITE}/"              # the site's root address, for links, og tags, the sitemap and the feed
