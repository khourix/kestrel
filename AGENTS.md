# AGENTS.md

## 1. What this repo is

Kestrel (formerly WarWatch) is a free, public early-warning dashboard for conflict risk. It is decision support, not a prediction.

## 2. Hard rules

1. Public data only. The repo is public, so private, client, home or family data stays out of it.
2. No key, token, password or path from your own machine in any file.
3. Pull before you push. `warwatch-bot` commits data to `main` all day.
4. Do not force-push a branch that is already pushed. `predstudy-fetch` and `nightlights-daily` commit data back to the branch
   that triggers them, and a force-push would drop it.
5. Do not edit the records in `forward/` by hand. Most are hash-chained, so one edit breaks the public proof.
6. The LLM forecaster (`llmcast.py`) reads only the headlines Kestrel collects, never a live web search, so the record shows
   what it read.

## 3. Layout and where to look

`docs/README.md` says how the docs are grouped. A study commits its plan before it reads its result.

## 4. Verify and merge

Before you open a PR, run `.agents/skills/verify-kestrel/verify.sh full` and paste its `summary.txt` in the PR body.

Work on a branch, push it and open the PR. Nothing reaches `main` outside a PR except the bot's data commits. A PR merges only
when CI is green and Anthony says so. GitHub does not enforce this, so it rests on you.

## 5. Key facts

- Live site: https://khourix.github.io/kestrel/
- Secret names are in `.github/secret-names.txt`. The values live only in Actions secrets.
- SAM.gov allows about 10 requests a day, so `slow.yml` runs once a day.
- BigQuery stays inside the free tier. Its budget is 1 US dollar and is still named `warwatch` in the Google Cloud console.

## 6. Workflow

Read `.agents/skills/verify-kestrel/SKILL.md` before a change. This file wins over pstack and over any global rule.
