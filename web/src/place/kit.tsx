/* The place parts on the ?kit page (KESTREL_SPEC.md 7.5): every state of every new component, fed sample data, so a reviewer
   sees each one without finding live data for it. Links here go nowhere. */
import type { Route, Tripwire, CountrySignal } from '../data/data'
import { ThreeFacts } from './facts'
import { PlaceHead, PlaceShell } from './shell'
import {
  Absent,
  ChangeList,
  GroupStrips,
  MembershipChips,
  NeighboursRow,
  ReadingBar,
  RoleTag,
  MembersStrip,
  SightBlock,
  SignalRow,
  TripwirePanel,
  type AbsentWhy,
} from './parts'

const go = (_: Route) => {}
const LINES = { watch: 50, elevated: 70, critical: 85 }
const TREND = Array.from({ length: 30 }, (_, i) => 20 + Math.round(10 * Math.sin(i / 4)) + i)
const wire = (id: string, short: string, on: boolean | null, x: Partial<Tripwire> = {}): Tripwire => ({
  id,
  short,
  name: short,
  on,
  date: on ? '2026-12-10' : null,
  since: on ? '2026-12-08' : null,
  src: null,
  tested: true,
  ...x,
})
const days = Array.from({ length: 30 }, (_, i) => `2026-11-${String(i + 1).padStart(2, '0')}`)
const sig = (role: CountrySignal['role'], x: Partial<CountrySignal> = {}): CountrySignal => ({
  id: `s_${role}`,
  label: 'News events',
  unit: 'events',
  says: 'Events in the news',
  source: 'GDELT',
  url: 'https://www.gdeltproject.org/',
  points: days.map((d, i) => [d, 40 + (i % 7) * 3] as [string, number]),
  day: '2026-11-30',
  latest: 58,
  kept: 400,
  usual: 45,
  role,
  test: { pass: true, where: 'AS' },
  group: 'News',
  z: 1.8,
  direction: 'up',
  ...x,
})

export function PlaceKit({ part, h }: { part: string; h: string }) {
  return (
    <>
      <h2 className="mb-2 mt-6 eyebrow">Places, every state</h2>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-3">
        <section className={part} aria-label="Place head">
          <h2 className={h}>P1 · Place head</h2>
          <PlaceHead
            kind="country"
            where="Asia"
            name="Iraq"
            state="shown"
            level="Watch"
            now="strikes"
            facts={
              <ThreeFacts
                now="strikes"
                next={{ level: 'Elevated', says: 'Warning', chance: '19%' }}
                danger={{ level: 'Critical', chance: 0.16 }}
                go={go}
              />
            }
          />
          <PlaceHead kind="country" where="Asia" name="Iraq" state="switched-off" now="strikes" />
          <PlaceHead kind="country" where="Antarctica" name="Antarctica" state="not-enough" />
          <PlaceHead kind="theatre" name="Sahel" state="provisional" />
        </section>
        <section className={part} aria-label="Reading bar">
          <h2 className={h}>P2 · Reading bar</h2>
          <ReadingBar score={62} lines={LINES} trend={TREND} label="Sample" />
          <ReadingBar score={34} lines={null} label="Sample, no lines" />
          <ReadingBar score={null} lines={null} label="Sample, none" />
        </section>
        <section className={part} aria-label="Membership chips">
          <h2 className={h}>P3 · Membership chips</h2>
          <MembershipChips members={[]} go={go} />
          <MembershipChips members={[{ theatre: 'iran', name: 'Iran', role: 'core' }]} go={go} />
          <MembershipChips
            members={[
              { theatre: 'iran', name: 'Iran', role: 'core' },
              { theatre: 'gulf', name: 'Gulf', role: 'party' },
              { theatre: 'syria', name: 'Syria', role: 'neighbour', provisional: true },
            ]}
            go={go}
          />
        </section>
        <section className={`${part} @container`} aria-label="Tripwire panel">
          <h2 className={h}>P4 · Tripwire panel</h2>
          <TripwirePanel
            scope="country"
            rows={[
              wire('tankers', 'Tankers forward', true),
              wire('airlines', 'Airliners thin out', false),
              wire('airspace', 'Airspace closed', null),
              wire('leave', 'Advisories raised', false, { tested: false }),
            ]}
          />
          <TripwirePanel
            scope="theatre"
            rows={[wire('tankers', 'Tankers forward', true, { place: { kind: 'country', id: 'qat', name: 'Qatar' } })]}
          />
          <TripwirePanel scope="country" rows={[]} />
        </section>
        <section className={part} aria-label="Signal rows and role tags">
          <h2 className={h}>P5 · Signal row, role tag</h2>
          <ul>
            <SignalRow s={sig('reading')} span="days" place="Iraq" />
            <SignalRow s={sig('context', { test: { pass: false, where: 'AS' } })} span="days" place="Iraq" />
            <SignalRow s={sig('sight', { group: null, z: null })} span="days" place="Iraq" />
            <SignalRow s={sig('reading')} span="days" place="Iraq" late />
            <SignalRow
              s={sig('context', {
                latest: null,
                usual: null,
                z: null,
                day: null,
                points: [],
                test: { pass: null, where: '' },
              })}
              span="days"
              place="Iraq"
            />
          </ul>
          <div className="flex flex-wrap gap-2">
            <RoleTag role="reading" test={{ pass: true, where: 'AF' }} />
            <RoleTag role="context" test={{ pass: false, where: 'AF' }} />
            <RoleTag role="sight" />
            <RoleTag role="context" test={{ pass: null, where: '' }} />
            <RoleTag role="context" test={{ pass: null, where: 'always' }} />
            <RoleTag role="reading" test={{ pass: true, where: 'AS' }} live={false} />
          </div>
        </section>
        <section className={part} aria-label="Group strips">
          <h2 className={h}>P6 · Group strips</h2>
          <GroupStrips
            domains={[
              { id: 'information', z: 2.1, contrib: 0.5, series: [] },
              { id: 'geospatial', z: 0.6, contrib: 0.3, series: [] },
            ]}
            missing={['financial', 'logistics', 'behavioral']}
          />
          <GroupStrips domains={[]} missing={[]} />
        </section>
        <section className={part} aria-label="Sight block">
          <h2 className={h}>P7 · Sight block</h2>
          <SightBlock
            sees={[
              { family: 'News', grade: 'good', says: 'many reports a day' },
              { family: 'Aircraft', grade: 'fair', says: 'some heard' },
              { family: 'Internet', grade: 'poor', says: 'few tests' },
              { family: 'Ships', grade: 'unknown', says: 'not read' },
            ]}
            health={{
              checked: '2026-12-12 04:30 UTC',
              families: [{ id: 'news_events', day: '2026-12-02', late: true }],
            }}
          />
        </section>
        <section className={part} aria-label="Neighbours row">
          <h2 className={h}>P8 · Neighbours row</h2>
          <NeighboursRow neighbours={[]} go={go} />
          <NeighboursRow
            neighbours={[
              { id: 'syr', name: 'Syria', now: 'war' },
              { id: 'irn', name: 'Iran', level: 'Watch', score: 55 },
              { id: 'jor', name: 'Jordan' },
            ]}
            go={go}
          />
          <NeighboursRow
            neighbours={['cod', 'cmr', 'tcd', 'nga', 'ner', 'sdn', 'ssd', 'caf', 'cog', 'gab'].map(id => ({
              id,
              name: id.toUpperCase(),
            }))}
            go={go}
            more={{ v: 'places', q: { kind: 'country' } }}
          />
        </section>
        <section className={part} aria-label="What changed here">
          <h2 className={h}>P9 · Change list</h2>
          <ChangeList changes={[]} />
          <ChangeList
            changes={[
              {
                day: '2026-12-11',
                place: { kind: 'country', id: 'irq', name: 'Iraq' },
                what: 'tripwire',
                from: '0',
                to: '1',
                text: 'Iraq: 1 tripwire on, up from 0.',
              },
              {
                day: '2026-12-09',
                place: { kind: 'country', id: 'irq', name: 'Iraq' },
                what: 'advice',
                from: '3',
                to: '4',
                text: "Iraq's travel advice moved from level 3 to level 4.",
              },
            ]}
          />
        </section>
        <section className={part} aria-label="Absent">
          <h2 className={h}>P10 · Absent</h2>
          {(['not-watched', 'not-enough', 'not-tested', 'provisional', 'late', 'switched-off'] as AbsentWhy[]).map(
            w => (
              <Absent
                key={w}
                why={w}
                detail={{
                  what: 'Fire detections',
                  source: 'NASA FIRMS',
                  name: 'Antarctica',
                  have: 'the news',
                  date: '2026-12-02',
                }}
              />
            ),
          )}
        </section>
        <section className={part} aria-label="Place shell">
          <h2 className={h}>P11 · Place shell: loading, failed, not found</h2>
          {(['loading', 'failed', 'notfound'] as const).map(st => (
            <div key={st} className="h-[220px] overflow-hidden rounded-r2 border border-line">
              <PlaceShell
                kind="country"
                tid={`kit-${st}`}
                crumbs={[['World', { v: 'brief' }], ['Iraq']]}
                back={{ v: 'brief' }}
                go={go}
                name="Iraq"
                tabs={[
                  ['now', 'Overview'],
                  ['signals', 'Signals'],
                ]}
                tab="now"
                onTab={() => {}}
                state={st}
                error={new Error('country/irq.json: HTTP 503')}
                retry={() => {}}
                head={<PlaceHead kind="country" name="Iraq" state="switched-off" />}
              />
            </div>
          ))}
        </section>
        <section className={part} aria-label="Members strip">
          <h2 className={h}>P12 · MembersStrip: without levels, and with them</h2>
          <MembersStrip
            go={go}
            members={[
              {
                kind: 'country',
                id: 'irn',
                name: 'Iran',
                role: 'core',
                level: null,
                score: null,
                now: 'strikes',
                tw: 1,
              },
              { kind: 'country', id: 'isr', name: 'Israel', role: 'party', level: null, score: null, now: null, tw: 0 },
              {
                kind: 'country',
                id: 'usa',
                name: 'United States',
                role: 'party',
                level: null,
                score: null,
                now: null,
                tw: 0,
              },
              {
                kind: 'country',
                id: 'irq',
                name: 'Iraq',
                role: 'neighbour',
                level: null,
                score: null,
                now: null,
                tw: 0,
              },
            ]}
          />
          <MembersStrip
            go={go}
            members={[
              {
                kind: 'country',
                id: 'irn',
                name: 'Iran',
                role: 'core',
                level: 'Watch',
                score: 58,
                now: 'strikes',
                tw: 2,
              },
              {
                kind: 'country',
                id: 'irq',
                name: 'Iraq',
                role: 'core',
                level: 'Normal',
                score: 21,
                now: null,
                tw: 0,
              },
            ]}
          />
        </section>
        <section className={part} aria-label="Site head">
          <h2 className={h}>P13 · PlaceHead for a site: no reading line</h2>
          <PlaceHead kind="site" where="Qatar" name="Al Udeid Air Base" state="none" />
        </section>
      </div>
    </>
  )
}
