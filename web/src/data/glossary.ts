import { NAME } from './brand'
/* The app's terms, written once. Each says what the word or number means, then where it comes from; the explainers (ui.tsx,
   Explain) and the glossary page read them from here, and warwatch/pages.py names them in the glossary's link preview.
   Every sentence follows the pipeline file it cites: change the code, change the sentence. */

export type Term = { term: string; says: string; from: string; see?: string }

export const TERMS = {
  /* theatrelife.CHANCE_LINES: country lines fitted on calm country-days (docs/ROLLUP.md, round 2, C6) */
  buildup: {
    term: 'Standing danger',
    says: 'How dangerous a country is: its chance of a serious escalation of fighting within 30 days, in four steps, Steady, Watch, Elevated and Critical. The chance is always shown beside the word, and both are drawn in violet, so they are never taken for an early warning.',
    from: `The chance is worked out from the country's record of deaths in fighting and from today's signals. A serious escalation is a week with at least 25 deaths that is also at least three times the country's usual. It is good at telling dangerous countries from calm ones. It has not shown that it can tell when an escalation will come, so read it as how dangerous a place is, not as a countdown.`,
  },
  lines: {
    term: 'Watch, Elevated and Critical',
    says: 'The steps of standing danger. Three lines on the chance of a serious escalation within 30 days: Watch from 1.0%, Elevated from 2.7% and Critical from 9.9%.',
    from: 'The lines were set on calm days from April 2024 to March 2025 and then tested on the days after. Of the calm days in that test, 12.1% read Watch or above and 1.6% read Critical. The limits were 15% and 3%.',
  },
  quiet: {
    term: 'Steady',
    says: 'A country is Steady when its chance of a serious escalation within 30 days is below 1.0%. A theatre is Steady when its early warning is under a 5% chance.',
    from: 'Most countries are Steady on most days. A country can be Steady while its signals are high, because an unusual day is not by itself a danger.',
  },
  /* theatrelife.roll_theatres: levelFrom "chance" for one core country, "members" for several */
  theatrelevel: {
    term: 'Three facts for every place',
    says: 'Every place leads with the same three facts, in the same order. Now says what is happening there today. Next four weeks is the early warning: whether things look likely to get worse soon. Standing danger is how dangerous a country is at any time.',
    from: 'The early warning belongs to a theatre, and standing danger to a country. A country shows the early warning of the theatre it is part of, and a theatre shows the danger of its most dangerous country, each with the name of the place it belongs to. Amber, orange and red always mean an early warning, and violet always means standing danger.',
    see: 'warning',
  },
  /* warning.py: WATCH 0.05, LINE 0.15, FRESH_JUMP 4 weeks; the record is flareup.json's */
  warning: {
    term: 'Early warning',
    says: 'Whether a theatre looks likely to flare up in the next four weeks. Watch starts at a 5% chance and Warning at 15%. A theatre is also on Watch for four weeks after an attack that betting markets had asked about. Flaring up means attacks have already jumped in the last four weeks counted, to ten or more. Deaths play no part.',
    from: 'It rests on two signs, each shown on its own: betting markets that ask about an attack by a date, and the pattern of weekly attack counts. The higher of the two sets the state. Each was tested on past years: the markets came before attacks they ask about, and the counts before jumps in attacks. With both on, 28 of 100 weeks at Warning from 2023 to 2026 were followed by a flare-up, against 7 of 100 at Steady. Nearly half of all flare-ups came with no sign, so Steady is not a promise.',
  },
  flareup: {
    term: 'Flare-up',
    says: "What the early warning tries to see coming: a week with at least five attacks and at least three times the theatre's usual, after a quiet spell, or a strike, attack at sea or outbreak recorded by hand in one of its core countries.",
    from: "The usual is the middle week of the year before. The quiet spell is 13 weeks without such a jump. Attacks are ACLED's weekly battles, explosions and attacks on civilians, one to two weeks late. When those are out of reach, UCDP's events stand in, three to seven weeks late.",
  },
  /* engine.logistic_score: 0 to 100, 50 at the Watch threshold and 90 at the Critical one; the thresholds are percentiles of a
     simulated calm world (engine.PCTS 0.90, 0.95, 0.99) */
  unusual: {
    term: 'Signals, 0 to 100',
    says: 'One number that says how far the signals of a country or theatre sit from their own usual today, taken together. It is not a chance of war, and it sets neither the early warning nor the standing danger.',
    from: "Built every run from the five signal groups. In a simulated calm world it stays below 50 on 90% of days and below 90 on 99%. It has not shown that it can forecast, so it is drawn in grey. The change beside it compares today with 7 days ago, both rebuilt from each signal's own history.",
  },
  now: {
    term: 'Now',
    says: 'What is already happening: War (fighting under way), Strikes (strikes or attacks, short of a war) or Tension (a stand-off, or little fighting). A dash means none of these.',
    from: 'Counted every month from the deaths UCDP records and the attacks ACLED records in each country. A theatre takes the most severe of its core countries. A word set by hand in the last two months comes first. It changes neither the early warning nor the standing danger, and they never change it.',
  },
  /* theatres.json status "provisional" (PER_COUNTRY.md, KESTREL_SPEC.md 8.4): the eight theatres listed before their record exists */
  provisional: {
    term: 'Provisional and emerging theatres',
    says: `A provisional theatre is one ${NAME} lists, with its countries, before it has a labelled history: the past events its signals are checked against. An emerging theatre is one ${NAME} opened itself, around a country outside every theatre that read Watch or above on 7 of 10 days and whose fighting crosses a border.`,
    from: `Fighting crosses a border when another state fights there, or when the same armed group fights on both sides of it, in UCDP's records of the last year. A war inside one country stays on that country's page. A provisional or emerging theatre is confirmed on its own after 30 days, once ${NAME} sees all its core countries at least fairly, and an emerging theatre closes after 60 days with no core country at Watch or above.`,
  },
  evidence: {
    term: 'Evidence grade',
    says: `How much weight a news report carries, from its source alone: Official (an authority that answers for it, such as UKMTO), Corroborated (two or more outlets at the same place on the same day), One source, and Claim (state media of a party to the fighting). ${NAME} checks none of them, and none counts in the signals number.`,
    from: 'Graded from who reported it, not from what it says. A grade is not a judgement of whether the report is true.',
  },
  context: {
    term: 'Context number',
    says: 'A number shown beside a theatre, such as ships crossing the Strait of Hormuz, that does not count in its signals number.',
    from: 'New sources start as context. They only count in the signals number, and only get warning colour, once they pass the same tests as the other signals.',
  },
  tripwire: {
    term: 'Tripwire',
    says: 'A fixed yes or no rule over the last 7 days on a costly, hard to reverse step, such as a US embassy departure order, airliners thinning out or airspace closing.',
    from: 'Each is replayed on the stored history to show how often it fired before past events. Tripwires never set the early warning or the standing danger, and do not enter the model.',
  },
  standing: {
    term: 'The test model’s ratio',
    says: "The 30-day theatre model's chance divided by that theatre's usual chance, so 1.5 means one and a half times its usual.",
    from: 'The model has to pass three checks before it counts. Until then this is shown for reference and sets no level or colour.',
  },
  sd: {
    term: 'SD',
    says: 'How far a signal sits from its own usual level, counted in steps of its usual spread (standard deviations). 2 or more is unusual, 3 or more is strong, and the scale stops at 5.',
    from: 'Each signal is compared with its own history (a year of daily values, or three years of monthly ones) using the median and the median absolute deviation, so one odd value cannot dominate. Only movement in the warning direction counts.',
  },
  strong: {
    term: 'Strong signal',
    says: 'A scoring signal that reads 3 or more from its own usual: 3 SD for most series.',
    from: 'Travel-advisory sums read 3 for each level they moved in 14 days, and ratings such as Crisis Group 2.5 for each point, so those are counted in their own steps, not SD.',
  },
  group: {
    term: 'Signal groups',
    says: 'The five families every signal belongs to, from the slowest to move to the fastest: Logistics, Markets, People, News and Physical.',
    from: "A group's number is its strongest signals combined, in SD. Signals that move together count once.",
  },
  Logistics: {
    term: 'Logistics',
    says: 'Armies must buy, ship and stock before they fight: contracts, tenders and trade flows.',
    from: 'It moves months ahead. Its data often arrives late, and late data counts at a quarter.',
  },
  Markets: {
    term: 'Markets',
    says: 'Money moves before armies: defence stocks, currencies, fuel and prediction markets.',
    from: 'It moves days ahead.',
  },
  People: {
    term: 'People',
    says: 'What governments, airlines and citizens do when they expect trouble: advisories, evacuations and alerts.',
    from: 'It moves days to hours ahead.',
  },
  News: {
    term: 'News',
    says: 'How the news and event record shifts: warning language and military-posture events.',
    from: 'It moves hours to days ahead.',
  },
  Physical: {
    term: 'Physical',
    says: 'Observable physical activity: aircraft, ships, jamming, closed airspace and internet blackouts.',
    from: 'It moves hours ahead.',
  },
  /* basewatch.py STATE_WHY and its counts */
  bright: {
    term: 'Bright objects',
    says: `Metal things such as aircraft, vehicles and ships show as bright points on radar. ${NAME} counts them on a site's aprons, harbour or grounds and compares the count with that site's own usual range.`,
    from: 'Sentinel-1 radar at 10 m, a pass every few days. Radar cannot tell what each object is, and aircraft in shelters do not show, so a change is a reason to look, not proof.',
  },
  /* firereview.py: dNBR 0.27 or more over the central kilometre; 1 hectare or more is a scar */
  scar: {
    term: 'Burn scar',
    says: 'Ground that turned dark in short-wave infrared between a clear Sentinel-2 picture before a fire and one after. At least 1 hectare burnt over the central kilometre counts as a scar.',
    from: "An automatic reading, not a person's. A scar shows that something burned, not what caused it.",
  },
  /* gfw.py: Sentinel-1 detections with no matching AIS, inside its waters boxes */
  dark: {
    term: 'Dark ships',
    says: 'Vessels seen on satellite radar that sent no matching AIS position signal, counted by Global Fishing Watch in 10 km squares.',
    from: 'Covered only inside its waters boxes: the Gulf, the Red Sea, the East Mediterranean, the Black Sea, the Taiwan Strait, the South China Sea, Korea and the Caribbean. The data runs a few days late.',
  },
  /* gfw.py: Global Fishing Watch's loitering events, which cover carrier vessels only */
  loiter: {
    term: 'Loitering',
    says: 'A carrier vessel, the kind of cargo ship that takes on catch from fishing boats at sea, that slowed or drifted for hours, as Global Fishing Watch records it. Other ships are not counted.',
    from: 'Covered only inside the same waters boxes as dark ships, a few days late. It can mean waiting for a berth as easily as anything else.',
  },
  forward: {
    term: 'Forward record',
    says: `Every day ${NAME} writes the model's chance for every theatre to a log before anything happens. Each line carries a fingerprint of the one before, so the log cannot be changed afterwards without it showing.`,
    from: 'A forecast is scored once its horizon has passed (30 days; 7 for the strike-wave target) and the event list has caught up with it. It is the planned harder test, read in full after 365 counted days; today the model is switched on only if it passes its three checks at a monthly refit.',
  },
} satisfies Record<string, Term>

export type TermKey = keyof typeof TERMS
export const term = (k: TermKey): Term => TERMS[k]
/* the order the glossary page lists them in */
export const ORDER: TermKey[] = [
  'now',
  'buildup',
  'lines',
  'quiet',
  'theatrelevel',
  'warning',
  'flareup',
  'provisional',
  'unusual',
  'sd',
  'strong',
  'group',
  'Logistics',
  'Markets',
  'People',
  'News',
  'Physical',
  'tripwire',
  'standing',
  'forward',
  'bright',
  'scar',
  'dark',
  'loiter',
  'evidence',
  'context',
]
