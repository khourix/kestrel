/* The parts of a place's page (place/parts.tsx) on the ?kit page, in every state, fed sample data, so that a reviewer sees each one
   without finding live data for it. Links here go nowhere. The cards and rows of the right panel are in place/panelkit.tsx. */
import type { CountrySignal } from '../data/data'
import { Absent, ChangeList, GroupStrips, ReadingBar, RoleTag, SignalRow, type AbsentWhy } from './parts'

const LINES = { watch: 50, elevated: 70, critical: 85 }
const TREND = Array.from({ length: 30 }, (_, i) => 20 + Math.round(10 * Math.sin(i / 4)) + i)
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
      <h2 className="mb-2 mt-6 eyebrow">Parts of a place's page, every state</h2>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-3">
        <section className={part} aria-label="Reading bar">
          <h2 className={h}>P1 · Reading bar</h2>
          <ReadingBar score={62} lines={LINES} trend={TREND} label="Sample" />
          <ReadingBar score={34} lines={null} label="Sample, no lines" />
          <ReadingBar score={null} lines={null} label="Sample, none" />
        </section>
        <section className={part} aria-label="Signal rows and role tags">
          <h2 className={h}>P2 · Signal row, role tag</h2>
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
          <h2 className={h}>P3 · Group strips</h2>
          <GroupStrips
            domains={[
              { id: 'information', z: 2.1, contrib: 0.5, series: [] },
              { id: 'geospatial', z: 0.6, contrib: 0.3, series: [] },
            ]}
            missing={['financial', 'logistics', 'behavioral']}
          />
          <GroupStrips domains={[]} missing={[]} />
        </section>
        <section className={part} aria-label="What changed here">
          <h2 className={h}>P4 · Change list</h2>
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
          <h2 className={h}>P5 · Absent</h2>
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
      </div>
    </>
  )
}
