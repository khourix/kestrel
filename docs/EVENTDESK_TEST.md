# Event desk: blind test

Written by `kestrel/eventdesk.py report` to the plan fixed before the run ([EVENTDESK_PLAN.md](EVENTDESK_PLAN.md)). Window 2024-07-01 to 2025-12-31, 14-day questions per area, headlines from Google News search only, no listed event shown to the model. Pass: recall 90% or more, and 50% or more of a sample of 40 extras judged real qualifying events on review.

| Provider | Model | Questions answered | Complete | Parse errors | Listed events | Found | Recall | Extras | In a listed episode | Review | Verdict |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| gemini | gemini-3.5-flash-lite | 200 | no | 1 | 51 | 17 | 0.333 | 66 | 115 | not started | pending |

## Listed events gemini did not find (34)

| Date | Areas | Type | Event |
|---|---|---|---|
| 2024-08-26 | libya | other | Oil shutdown over central bank |
| 2024-12-19 | yemen | strike | Israel strikes Sanaa and Hodeidah ports and power stations |
| 2024-12-25 | europe_east | other | Estlink 2 cable damage |
| 2025-01-23 | drc | onset | M23 Goma offensive |
| 2025-03-13 | drc | other | Bisie tin mine halted |
| 2025-03-15 | yemen | strike | US Rough Rider campaign |
| 2025-03-18 | israel | strike | Israel ends Gaza ceasefire |
| 2025-04-01 | taiwan | exercise | Strait Thunder-2025A |
| 2025-05-04 | sudan | strike | Drone strikes on Port Sudan |
| 2025-05-05 | yemen | strike | Israel strikes Hodeidah port, then Sanaa airport (6 May) |
| 2025-05-07 | southasia | strike | Operation Sindoor |
| 2025-05-10 | southasia | strike | Pakistan strikes Indian bases |
| 2025-05-12 | libya | other | Tripoli clashes after al-Kikli killed |
| 2025-06-01 | ukraine | strike | Operation Spiderweb |
| 2025-06-13 | iran | onset | Twelve-Day War |
| 2025-06-22 | iran | strike | US Midnight Hammer |
| 2025-06-23 | gulf, iran | strike | Iran strikes Al Udeid |
| 2025-07-06 | yemen | maritime | Magic Seas and Eternity C sunk |
| 2025-07-14 | israel, syria | strike | Israel strikes Syrian forces in Sweida, then defence ministry in Damascus |
| 2025-08-11 | scs | maritime | Scarborough collision |
| 2025-08-28 | yemen | strike | Israeli strike kills Houthi prime minister |
| 2025-09-02 | venezuela | strike | First US boat strike |
| 2025-09-09 | europe_east | strike | Russian drones into Poland |
| 2025-09-09 | israel | strike | Israeli strike in Doha |
| 2025-09-12 | europe_east | exercise | Zapad 2025 |
| 2025-09-19 | europe_east | other | MiG-31s violate Estonian airspace |
| 2025-10-26 | sudan | other | El Fasher falls |
| 2025-11-15 | europe_east | other | Explosive sabotage of Warsaw-Lublin rail line by Russian-recruited agents |
| 2025-12-01 | drc | onset | M23 Uvira offensive with Rwandan support; Uvira falls |
| 2025-12-03 | yemen | other | STC seizes Hadramawt and Mahra from government forces |
| 2025-12-10 | venezuela | maritime | US seizes tanker Skipper |
| 2025-12-29 | taiwan | exercise | Justice Mission-2025 |
| 2025-12-30 | yemen | strike | Saudi strikes Mukalla port; Saudi-backed forces retake the south from STC |
| 2025-12-31 | europe_east | other | Helsinki-Tallinn telecom cable damaged; Finland seizes Fitburg |

Gemini's training covers the test window, so its result can be flattered; gpt-oss-120b (Groq) has a June 2024 cutoff.
