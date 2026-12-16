# Phase 3 gate, 16 December 2026

Written by `tools/phase3-gate.py`; the test is in its docstring, written down before the first run (the diagnostic columns came after it and decide nothing). A theatre's members (warwatch/data/theatres.json; core and party 1, spillover 0.5) added up, against the theatre series the model reads today: Pearson r of 7-day means over the last 365 days (monthly means per day back to 2018 for UCDP), tracking at r >= 0.5; a family passes when it tracks in 75% of the theatres with enough data on both sides. Core members alone are shown for diagnosis only.

## Every family has a country record

| Family | Country record |
|---|---|
| Air | countrysignals adsb (military aircraft), gpsjam (aircraft heard, bad GPS) |
| Events | countrysignals gdelt, gdelt_tr |
| Airspace | countrysignals notam, gpsjam |
| Satellite | countrysignals firms_n20, firms_n21 |
| Conflict events, Unrest | countrysignals ucdp; lake acled (country outlook) |
| Ports | countrysignals portwatch |
| Expert | CrisisWatch lists (country outlook) |
| Censorship | countrysignals ooni |

## Theatre sums against the theatre series

| Family | Verdict | Theatres that track | Core only, for diagnosis | Waiting |
|---|---|---:|---:|---:|
| Threats and shows of force (GDELT) | passes | 14 of 17 | 17 of 17 | 0 |
| Fire detections (NASA FIRMS) | does not pass | 4 of 7 | 7 of 7 | 0 |
| Port calls (IMF PortWatch) | does not pass | 9 of 17 | 17 of 17 | 0 |
| Military aircraft (adsb.lol) | waiting for data | 0 of 0 | 0 of 0 | 15 |
| Airspace warnings (FAA NOTAMs) | waiting for data | 0 of 0 | 0 of 0 | 17 |
| Bad GPS share (GPSJam) | does not pass | 8 of 15 | 10 of 15 | 2 |
| Web interference share (OONI) | does not pass | 7 of 14 | 13 of 14 | 1 |
| Deaths in organised violence (UCDP) | does not pass | 10 of 15 | 10 of 15 | 2 |

### Threats and shows of force (GDELT): passes

Country metric `news_preforce`, theatre series `gdelt_preforce_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 0.92 | 0.98 | 0.90 | 2.5 |
| europe_east | tracks | 0.78 | 1.00 | 0.65 | 5.5 |
| iran | tracks | 0.97 | 1.00 | 0.90 | 5 |
| iraq | tracks | 0.78 | 1.00 | 0.50 | 74 |
| gulf | tracks | 0.72 | 1.00 | 0.63 | 5.5 |
| lebanon | tracks | 0.87 | 1.00 | 0.76 | 9.6 |
| syria | does not track | 0.36 | 1.00 | 0.43 | 90 |
| yemen | does not track | -0.08 | 1.00 | 0.06 | 1.4e+02 |
| israel | tracks | 0.94 | 0.98 | 0.77 | 2.2 |
| taiwan | tracks | 0.79 | 1.00 | 0.52 | 8 |
| scs | does not track | 0.41 | 1.00 | 0.40 | 3.9 |
| korea | tracks | 1.00 | 1.00 | 0.97 | 1.4 |
| southasia | tracks | 1.00 | 1.00 | 1.00 | 1 |
| libya | tracks | 1.00 | 1.00 | 1.00 | 1 |
| sudan | tracks | 1.00 | 1.00 | 1.00 | 1 |
| drc | tracks | 0.71 | 1.00 | 0.63 | 2.5 |
| venezuela | tracks | 0.70 | 1.00 | 0.55 | 80 |

### Fire detections (NASA FIRMS): does not pass

Country metric `fires`, theatre series `firms_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 0.86 | 0.99 | 0.88 | 8.9 |
| europe_east | does not track | 0.32 | 0.79 | 0.72 | 20 |
| iran | does not track | 0.23 | 0.84 | 0.39 | 1.4 |
| yemen | does not track | -0.47 | 0.52 | -0.53 | 2.5 |
| israel | tracks | 0.61 | 0.68 | 0.67 | 3.4 |
| korea | tracks | 0.61 | 0.64 | 0.82 | 0.63 |
| libya | tracks | 0.96 | 0.96 | 0.97 | 0.94 |

### Port calls (IMF PortWatch): does not pass

Country metric `port_calls`, theatre series `ports_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | does not track | 0.46 | 1.00 | 0.60 | 1e+02 |
| europe_east | does not track | 0.20 | 0.58 | 0.25 | 6.1 |
| iran | tracks | 0.61 | 0.91 | 0.44 | 23 |
| iraq | does not track | 0.18 | 1.00 | 0.02 | 56 |
| gulf | tracks | 0.97 | 1.00 | 0.75 | 1.5 |
| lebanon | tracks | 0.81 | 0.99 | 0.85 | 3.2 |
| syria | does not track | 0.48 | 1.00 | 0.44 | 87 |
| yemen | does not track | 0.50 | 1.00 | 0.49 | 1.2e+02 |
| israel | tracks | 0.52 | 1.00 | 0.58 | 3.7 |
| taiwan | does not track | 0.28 | 0.98 | 0.04 | 16 |
| scs | does not track | -0.12 | 0.85 | -0.11 | 14 |
| korea | tracks | 0.74 | 0.99 | 0.76 | 2.9 |
| southasia | tracks | 0.92 | 0.92 | 0.73 | 14 |
| libya | tracks | 1.00 | 1.00 | 1.00 | 1 |
| sudan | tracks | 1.00 | 1.00 | 0.99 | 1 |
| drc | tracks | 1.00 | 1.00 | 1.00 | 1 |
| venezuela | does not track | -0.07 | 0.70 | -0.04 | 30 |

### Military aircraft (adsb.lol): waiting for data

Country metric `air_mil`, theatre series `adsb_<theatre>_mil`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | waiting: 0 of 8 weeks | | | | |
| europe_east | waiting: 0 of 8 weeks | | | | |
| iran | waiting: 0 of 8 weeks | | | | |
| iraq | waiting: 0 of 8 weeks | | | | |
| gulf | waiting: 0 of 8 weeks | | | | |
| lebanon | waiting: 0 of 8 weeks | | | | |
| syria | waiting: 0 of 8 weeks | | | | |
| yemen | waiting: 0 of 8 weeks | | | | |
| israel | waiting: 0 of 8 weeks | | | | |
| taiwan | waiting: 0 of 8 weeks | | | | |
| scs | waiting: 0 of 8 weeks | | | | |
| korea | waiting: 0 of 8 weeks | | | | |
| southasia | waiting: 0 of 8 weeks | | | | |
| libya | waiting: 0 of 8 weeks | | | | |
| venezuela | waiting: 0 of 8 weeks | | | | |

### Airspace warnings (FAA NOTAMs): waiting for data

Country metric `airspace_warn`, theatre series `notam_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | waiting: 0 of 8 weeks | | | | |
| europe_east | waiting: 0 of 8 weeks | | | | |
| iran | waiting: 0 of 8 weeks | | | | |
| iraq | waiting: 0 of 8 weeks | | | | |
| gulf | waiting: 0 of 8 weeks | | | | |
| lebanon | waiting: 0 of 8 weeks | | | | |
| syria | waiting: 0 of 8 weeks | | | | |
| yemen | waiting: 0 of 8 weeks | | | | |
| israel | waiting: 0 of 8 weeks | | | | |
| taiwan | waiting: 0 of 8 weeks | | | | |
| scs | waiting: 0 of 8 weeks | | | | |
| korea | waiting: 0 of 8 weeks | | | | |
| southasia | waiting: 0 of 8 weeks | | | | |
| libya | waiting: 0 of 8 weeks | | | | |
| sudan | waiting: 0 of 8 weeks | | | | |
| drc | waiting: 0 of 8 weeks | | | | |
| venezuela | waiting: 0 of 8 weeks | | | | |

### Bad GPS share (GPSJam): does not pass

Country metric `air_badgps`, theatre series `gpsjam_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | does not track | 0.19 | 0.31 | 0.19 | 2.2 |
| europe_east | does not track | 0.06 | 0.39 | -0.01 | 1.3 |
| iran | does not track | 0.14 | 0.72 | 0.13 | 0.013 |
| iraq | tracks | 0.69 | 0.94 | 0.62 | 0.045 |
| gulf | tracks | 0.96 | 0.96 | 0.92 | 0.84 |
| lebanon | tracks | 0.96 | 0.97 | 0.80 | 0.6 |
| syria | does not track | 0.43 | 0.93 | 0.50 | 0.044 |
| yemen | does not track | -0.37 |  | -0.41 | 0.22 |
| israel | tracks | 0.98 | 0.97 | 0.91 | 1.3 |
| taiwan | tracks | 0.65 | 0.68 | 0.45 | 0.91 |
| scs | does not track | 0.29 | 0.14 | 0.24 | 1.1 |
| korea | tracks | 0.88 | 0.90 | 0.76 | 0.81 |
| southasia | tracks | 1.00 | 1.00 | 0.98 | 0.36 |
| libya | tracks | 0.93 | 0.93 | 0.90 | 0.96 |
| sudan | waiting: 0 of 8 weeks | | | | |
| drc | waiting: 0 of 8 weeks | | | | |
| venezuela | does not track | -0.08 | 0.01 | -0.13 | 0.15 |

### Web interference share (OONI): does not pass

Country metric `net_blocked`, theatre series `ooni_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | does not track | -0.39 | 1.00 | -0.34 | 4.1e+02 |
| europe_east | does not track | -0.42 | 0.52 | -0.37 | 1.1e+03 |
| iran | does not track | 0.44 | 1.00 | 0.28 | 23 |
| lebanon | tracks | 0.56 | 1.00 | 0.72 | 1.3e+02 |
| syria | does not track | 0.12 | 1.00 | 0.21 | 39 |
| yemen | does not track | 0.24 | 1.00 | 0.24 | 23 |
| israel | tracks | 0.71 | 1.00 | 0.64 | 6.1e+02 |
| taiwan | does not track | -0.05 | 1.00 | -0.02 | 1.2e+03 |
| scs | does not track | -0.03 | 0.47 | -0.02 | 1.1e+03 |
| korea | tracks | 0.96 | 1.00 | 0.98 | 74 |
| southasia | tracks | 0.89 | 0.89 | 0.88 | 1.2e+02 |
| libya | tracks | 1.00 | 1.00 | 1.00 | 1e+02 |
| sudan | waiting: 2 of 8 weeks | | | | |
| drc | tracks | 0.96 | 1.00 | 0.96 | 99 |
| venezuela | tracks | 0.77 | 1.00 | 0.75 | 35 |

### Deaths in organised violence (UCDP): does not pass

Country metric `deaths`, theatre series `ucdp_deaths_<theatre>`.

| Theatre | Result | r, all members | r, core only | Rank r, all members | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 1.00 | 1.00 | 1.00 | 1 |
| europe_east | does not track | -0.05 | 0.00 | 0.54 | 13 |
| iran | tracks | 0.94 | 0.94 | 0.21 | 0.52 |
| iraq | does not track | -0.07 | 0.45 | 0.52 | 0.5 |
| gulf | does not track | 0.23 | 0.15 | 0.65 | 9.1 |
| lebanon | tracks | 0.56 | 0.60 | 0.71 | 0.00061 |
| syria | tracks | 0.97 | 0.98 | 0.91 | 1 |
| yemen | does not track | 0.02 | 0.03 | 0.72 | 1.1 |
| israel | tracks | 0.62 | 0.92 | 0.92 | 0.76 |
| taiwan | no variation on one side (106 months) | | | | |
| scs | tracks | 0.57 | 0.57 | 0.49 | 3.6 |
| korea | no variation on one side (106 months) | | | | |
| southasia | does not track | -0.26 | -0.26 | -0.27 | 0.5 |
| libya | tracks | 1.00 | 1.00 | 0.99 | 1 |
| sudan | tracks | 1.00 | 1.00 | 0.85 | 0.86 |
| drc | tracks | 0.99 | 0.99 | 0.96 | 1 |
| venezuela | tracks | 0.97 | 0.50 | 0.94 | 0.63 |
