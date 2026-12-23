---
name: verify-kestrel
description: "Prove a Kestrel change works: unit tests, an offline demo render of the data, the app built and written at every address and opened at laptop and phone size in both themes, the probability model, the forward-record chain, and the freshness of the live page. Use before a commit (quick), before a PR (full), and when asked whether the live site is healthy (live-read)."
---

# verify-kestrel

Kestrel is a static site. `kestrel/run.py` writes `site/`, and `kestrel/pages.py` writes the app
from `web/` at every address. There is no server: "launch" means render into a temp folder.

## Run it

    .agents/skills/verify-kestrel/verify.sh quick      # never-list guard, instruction files, unit tests (about 3 min)
    .agents/skills/verify-kestrel/verify.sh full       # quick, then the demo render, the app build and smoke (about 15 min)
    .agents/skills/verify-kestrel/verify.sh live-read  # reads the live audit.json
    .agents/skills/verify-kestrel/verify.sh list       # every check and what it proves

`list` is the truth about what is proven: each check carries its one-line claim in `checks.py`.
`full` needs no network, `python3` 3.9 or newer, Node 22 with `web/node_modules` (`npm ci` in `web/`
once), and Playwright's Chromium.

Paste `summary.txt` in the PR body. Proof standard: a check passes on what it observed in the files,
the rendered DOM or the live response, never on a command's exit code alone.

## Doctor

If `never-guard` fails, stop. The guard is broken and no other check is safe to run.
If `unit-tests` fails, read `.verify-evidence/<run>/unit-tests.log`.

## Never

`NEVER` in `checks.py` refuses these commands in code, and `never-guard` tests that it does. Do not
run them by hand either.

- `git push` of any kind.
- `gh workflow run`, `gh workflow enable`, `gh workflow disable`, `gh pr merge`, and any `gh api`
  call that writes.
- `kestrel/run.py` without `--demo`. The real run fetches live sources and appends to the records.
- `kestrel/validate.py fit` and `kestrel/forward_score.py`. They rewrite committed docs and records.
- Any edit to `forward/log.csv`, `log_armed.csv`, `log_wave.csv` or `tells.csv`.
