# Sentinel-1 from CDSE: compare, then decide

Written on 18 December 2026, before any comparison was read. The base watch reads Sentinel-1 from Planetary
Computer, whose terrain-corrected copy arrives a median of about 20 hours after the pass. Its own test passes only
when a pass is known the day it is taken (COPERNICUS_COUNTRY.md), and the Copernicus Data Space Ecosystem (CDSE)
publishes the same scenes within about three hours. `warwatch/cdse.py` can read the newest scenes from CDSE
(`WARWATCH_S1_SOURCE=cdse`). Before that becomes the default, the two sources are compared on the same scenes.

## Compare mode

`imagery.yml` runs the base watch with `WARWATCH_S1_SOURCE=compare` unless the repository variable says otherwise.
Everything still comes from Planetary Computer. For up to 10 site windows a run (`basewatch.COMPARE_MAX`, four runs
a day), the scene just read is read again from CDSE, and `warwatch/history/basewatch_s1compare.csv` gets one row
per site part: the scene, site, date, orbit, part, the radar count (`blobs@-3`) from each source, the hours from the
pass to CDSE's publication (`lag_h`), and the processing units the read cost (`pu_window`, from Sentinel Hub's answer).

The cap keeps compare mode to at most 40 reads a day. CDSE's free tier is 10,000 processing units a month, shared
with the NO2 job (about 24 a run, two runs a day).

From 19 December, a window in which Planetary Computer measured no part is not read again from CDSE, since it can
give no row, so it costs neither units nor a place under the cap. The run's `compare:` line counts each reason a
window or part gave no row, and the log names each part that lies half outside the CDSE reading, with how much of it
CDSE covered. The rule below is unchanged.

## The rule

`python3 warwatch/basewatch.py --s1-verdict` reads the file and gives one of three answers.

- **Wait** until there are at least 150 compared site parts from at least 25 sites, over at least 7 days.
- **Pass** when all of these hold:
  1. The two counts rank the same: rank correlation of at least 0.9.
  2. They agree in size: the median of |CDSE − PC| / max(PC, 1) is at most 0.15.
  3. Neither reads higher as a rule: the median of (CDSE − PC) / max(PC, 1) is within ±0.10.
  4. CDSE is fast: the median delay from the pass to publication is at most 6 hours.
  5. CDSE is affordable: the median units per window, times the site scenes the base watch read in the last 30
     days, is at most 4,000 a month.
- **Fail** otherwise.

On a pass, a pull request sets the default to `cdse`. On a fail, the default goes back to `pc`, and the result and
the failing test are written here. Either way compare mode ends, so its reads stop.
