# Phase 3 gate, 18 December 2026

Written by `tools/phase3-gate.py`; the test is in its docstring, written down before the first run. A theatre's members added up with the sum weights in warwatch/data/theatres.json (core 1, party 0, spillover 0), against the theatre series the model reads today: Pearson r of 7-day means over the last 365 days (monthly means per day back to 2018 for UCDP), tracking at r >= 0.5; a family passes when it tracks in 75% of the theatres with enough data on both sides.

The first run, on 16 December, added members up as THEATRES.md said then: core and party 1, spillover 0.5. Only the news family passed; a party's whole country swamped the sums (the United States in Iran's, Russia in Ukraine's, China in the South China Sea's). Anthony then decided that a theatre adds up its core members only, and parties and neighbours count through their own country's chance. That choice was made after seeing the data, so the sum with the earlier weights stays beside each result. It and the rank correlation decide nothing.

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

| Family | Verdict | Theatres that track | With the earlier weights | Waiting |
|---|---|---:|---:|---:|
| Threats and shows of force (GDELT) | passes | 17 of 17 | 14 of 17 | 0 |
| Fire detections (NASA FIRMS) | passes | 7 of 7 | 4 of 7 | 0 |
| Port calls (IMF PortWatch) | passes | 17 of 17 | 9 of 17 | 0 |
| Military aircraft (adsb.lol) | does not pass | 9 of 14 | 9 of 14 | 1 |
| Airspace warnings (FAA NOTAMs) | waiting for data | 0 of 0 | 0 of 0 | 17 |
| Bad GPS share (GPSJam) | does not pass | 10 of 14 | 8 of 14 | 3 |
| Web interference share (OONI) | passes | 13 of 14 | 7 of 14 | 1 |
| Deaths in organised violence (UCDP) | does not pass | 10 of 15 | 10 of 15 | 2 |

### Threats and shows of force (GDELT): passes

Country metric `news_preforce`, theatre series `gdelt_preforce_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 0.98 | 0.92 | 0.98 | 0.95 |
| europe_east | tracks | 1.00 | 0.79 | 1.00 | 1 |
| iran | tracks | 1.00 | 0.97 | 1.00 | 1 |
| iraq | tracks | 1.00 | 0.77 | 1.00 | 1 |
| gulf | tracks | 1.00 | 0.72 | 1.00 | 1 |
| lebanon | tracks | 1.00 | 0.87 | 1.00 | 1 |
| syria | tracks | 1.00 | 0.31 | 1.00 | 1 |
| yemen | tracks | 1.00 | -0.07 | 1.00 | 1 |
| israel | tracks | 0.98 | 0.94 | 0.93 | 0.95 |
| taiwan | tracks | 1.00 | 0.79 | 1.00 | 1 |
| scs | tracks | 1.00 | 0.41 | 1.00 | 1 |
| korea | tracks | 1.00 | 1.00 | 1.00 | 1 |
| southasia | tracks | 1.00 | 1.00 | 1.00 | 1 |
| libya | tracks | 1.00 | 1.00 | 1.00 | 1 |
| sudan | tracks | 1.00 | 1.00 | 1.00 | 1 |
| drc | tracks | 1.00 | 0.69 | 1.00 | 1 |
| venezuela | tracks | 1.00 | 0.69 | 0.98 | 1.2 |

### Fire detections (NASA FIRMS): passes

Country metric `fires`, theatre series `firms_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 0.99 | 0.86 | 0.98 | 0.45 |
| europe_east | tracks | 0.80 | 0.33 | 0.90 | 0.47 |
| iran | tracks | 0.84 | 0.24 | 0.84 | 0.29 |
| yemen | tracks | 0.53 | -0.47 | 0.56 | 0.016 |
| israel | tracks | 0.68 | 0.61 | 0.74 | 0.028 |
| korea | tracks | 0.65 | 0.62 | 0.78 | 0.34 |
| libya | tracks | 0.96 | 0.96 | 0.97 | 0.94 |

### Port calls (IMF PortWatch): passes

Country metric `port_calls`, theatre series `ports_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 1.00 | 0.45 | 1.00 | 1 |
| europe_east | tracks | 0.50 | 0.11 | 0.48 | 3.5 |
| iran | tracks | 1.00 | 0.57 | 1.00 | 1 |
| iraq | tracks | 1.00 | 0.32 | 1.00 | 1 |
| gulf | tracks | 0.99 | 0.95 | 0.97 | 1.3 |
| lebanon | tracks | 1.00 | 0.82 | 1.00 | 1 |
| syria | tracks | 1.00 | 0.46 | 1.00 | 1 |
| yemen | tracks | 1.00 | 0.50 | 1.00 | 1 |
| israel | tracks | 1.00 | 0.53 | 1.00 | 1 |
| taiwan | tracks | 1.00 | 0.29 | 1.00 | 1 |
| scs | tracks | 0.88 | -0.16 | 0.89 | 3 |
| korea | tracks | 1.00 | 0.74 | 1.00 | 1 |
| southasia | tracks | 0.92 | 0.92 | 0.70 | 14 |
| libya | tracks | 1.00 | 1.00 | 1.00 | 1 |
| sudan | tracks | 1.00 | 1.00 | 1.00 | 1 |
| drc | tracks | 1.00 | 1.00 | 1.00 | 1 |
| venezuela | tracks | 0.67 | 0.08 | 0.63 | 2 |

### Military aircraft (adsb.lol): does not pass

Country metric `air_mil`, theatre series `adsb_<theatre>_mil`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | does not track | 0.04 | 0.70 | 0.13 | 0.004 |
| europe_east | tracks | 0.81 | 0.79 | 0.65 | 0.91 |
| iran | does not track | 0.29 | 0.07 | 0.35 | 0.0038 |
| iraq | tracks | 0.64 | 0.08 | 0.55 | 0 |
| gulf | tracks | 0.98 | 0.98 | 0.99 | 1.1 |
| lebanon | does not track | 0.25 | 0.10 | 0.15 | 0.33 |
| syria | does not track | 0.24 | 0.11 | 0.19 | 0.19 |
| yemen | no variation on one side (51 weeks) | | | | |
| israel | tracks | 0.93 | 0.97 | 0.94 | 0.56 |
| taiwan | tracks | 0.82 | 0.55 | 0.81 | 0.91 |
| scs | tracks | 0.92 | 0.82 | 0.89 | 0.9 |
| korea | tracks | 0.94 | 0.89 | 0.92 | 0.75 |
| southasia | tracks | 0.53 | 0.53 | 0.56 | 1.6 |
| libya | tracks | 0.61 | 0.61 | 0.61 | 0.17 |
| venezuela | does not track | 0.29 | 0.29 | 0.57 | 0 |

### Airspace warnings (FAA NOTAMs): waiting for data

Country metric `airspace_warn`, theatre series `notam_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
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

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | does not track | 0.31 | 0.19 | 0.15 | 2.4 |
| europe_east | does not track | 0.39 | 0.06 | 0.38 | 1.1 |
| iran | tracks | 0.72 | 0.14 | 0.72 | 0.81 |
| iraq | tracks | 0.94 | 0.69 | 0.80 | 1.3 |
| gulf | tracks | 0.96 | 0.96 | 0.92 | 0.81 |
| lebanon | tracks | 0.97 | 0.96 | 0.73 | 0.95 |
| syria | tracks | 0.93 | 0.43 | 0.92 | 1.1 |
| yemen | waiting: 0 of 8 weeks | | | | |
| israel | tracks | 0.97 | 0.98 | 0.90 | 2.2 |
| taiwan | tracks | 0.68 | 0.65 | 0.75 | 4 |
| scs | does not track | 0.14 | 0.29 | 0.11 | 1.8 |
| korea | tracks | 0.90 | 0.88 | 0.84 | 1.2 |
| southasia | tracks | 1.00 | 1.00 | 0.98 | 0.36 |
| libya | tracks | 0.93 | 0.93 | 0.90 | 0.96 |
| sudan | waiting: 0 of 8 weeks | | | | |
| drc | waiting: 0 of 8 weeks | | | | |
| venezuela | does not track | 0.01 | -0.08 | 0.10 | 0.052 |

### Web interference share (OONI): passes

Country metric `net_blocked`, theatre series `ooni_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 1.00 | -0.39 | 1.00 | 1e+02 |
| europe_east | tracks | 0.52 | -0.42 | 0.57 | 1.3e+02 |
| iran | tracks | 1.00 | 0.43 | 1.00 | 1e+02 |
| lebanon | tracks | 1.00 | 0.56 | 1.00 | 1e+02 |
| syria | tracks | 1.00 | 0.11 | 1.00 | 1e+02 |
| yemen | tracks | 1.00 | 0.24 | 1.00 | 1e+02 |
| israel | tracks | 1.00 | 0.71 | 0.99 | 99 |
| taiwan | tracks | 1.00 | -0.05 | 1.00 | 1e+02 |
| scs | does not track | 0.47 | -0.03 | 0.92 | 1.2e+02 |
| korea | tracks | 1.00 | 0.96 | 1.00 | 1e+02 |
| southasia | tracks | 0.90 | 0.90 | 0.91 | 1.2e+02 |
| libya | tracks | 0.99 | 0.99 | 1.00 | 1e+02 |
| sudan | waiting: 2 of 8 weeks | | | | |
| drc | tracks | 1.00 | 0.96 | 1.00 | 1e+02 |
| venezuela | tracks | 1.00 | 0.76 | 1.00 | 1e+02 |

### Deaths in organised violence (UCDP): does not pass

Country metric `deaths`, theatre series `ucdp_deaths_<theatre>`.

| Theatre | Result | r | r, earlier weights | Rank r | Member sum / theatre series (median) |
|---|---|---:|---:|---:|---:|
| ukraine | tracks | 1.00 | 1.00 | 0.99 | 1 |
| europe_east | does not track | 0.00 | -0.05 | 0.15 | 0 |
| iran | tracks | 0.94 | 0.94 | 0.24 | 0.022 |
| iraq | does not track | 0.45 | -0.07 | 0.76 | 0.35 |
| gulf | does not track | 0.15 | 0.23 | 0.30 | 0 |
| lebanon | tracks | 0.60 | 0.56 | 0.74 | 0 |
| syria | tracks | 0.98 | 0.97 | 0.94 | 0.98 |
| yemen | does not track | 0.03 | 0.02 | 0.79 | 0.66 |
| israel | tracks | 0.92 | 0.62 | 0.47 | 0.073 |
| taiwan | no variation on one side (106 months) | | | | |
| scs | tracks | 0.57 | 0.57 | 0.49 | 3.6 |
| korea | no variation on one side (106 months) | | | | |
| southasia | does not track | -0.26 | -0.26 | -0.27 | 0.5 |
| libya | tracks | 1.00 | 1.00 | 0.99 | 1 |
| sudan | tracks | 1.00 | 1.00 | 0.85 | 0.86 |
| drc | tracks | 0.99 | 0.99 | 0.96 | 1 |
| venezuela | tracks | 0.50 | 0.97 | 0.24 | 0 |
