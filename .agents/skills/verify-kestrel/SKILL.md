---
name: verify-kestrel
description: "Prove a Kestrel change works. Use before a commit (quick), before a PR (full), and when asked whether the live site is healthy (live-read)."
---

# verify-kestrel

    .agents/skills/verify-kestrel/verify.sh quick      # about 3 min
    .agents/skills/verify-kestrel/verify.sh full       # quick, then the demo render, the app build and smoke; about 15 min
    .agents/skills/verify-kestrel/verify.sh live-read  # the live site's audit.json
    .agents/skills/verify-kestrel/verify.sh list       # every check and what it proves

`full` needs Python 3.9 or newer, Node 22, Playwright's Chromium, and `npm ci && npm run fonts` run once in `web/`: the fonts are
not committed, and the build fails without them. After that it needs no network.
There is no server: it renders into a temp folder.

A check passes on what it saw in the files, the page or the live response, never on an exit code alone. If you add one, hold it
to that.

If `never-guard` fails, stop: the guard that keeps the other checks from doing damage is broken. When another check fails, read
its log in `.verify-evidence/<run>/`.

## What not to run by hand

The script refuses these itself. They change the live records or the public repo, so do not run them yourself either.

- `kestrel/run.py` without `--demo`. It fetches live sources and appends to the records.
- `kestrel/validate.py fit` and `kestrel/forward_score.py`. They rewrite committed docs and records.
- `gh workflow run`, `enable` or `disable`.
- Any edit to a file in `forward/`.
- A push to `main`, `gh pr merge` or another `gh api` write, except what AGENTS.md section 4 asks for: pushing your branch,
  opening and updating its PR, and merging it once Anthony has said yes.
