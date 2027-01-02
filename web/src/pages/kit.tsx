import { useState } from 'react'
import { ChevronLeft, ChevronRight, X } from 'lucide-react'
import {
  Tabs,
  NowMark,
  Tag,
  Spark,
  LevelChip,
  Explain,
  Opening,
  Facts,
  Skeleton,
  Shape,
  Failed,
  Note,
  Strip,
  Door,
  Block,
  Section,
} from '../components/ui'
import { Count } from '../components/count'
import { BTN, chip, Field, Select } from '../components/control'
import { Kept, SwitchLook } from '../components/glide'
import { Popover, usePopover } from '../components/popover'
import { Tile } from './views'
import { VList } from '../components/vlist'
import { GRADE_WORD, gradeClass, type Grade } from '../data/grade'
import { StatusBar } from '../app/health'
import {
  Pane,
  Pager,
  usePager,
  Drawer,
  DrawerClose,
  LightPanel,
  ScoreTile,
  StatusFilter,
  CoachMark,
  Keys,
  More,
  JumpChips,
} from '../components/pane'
import type { BriefTheatre, Level, Tell, WarnState } from '../data/data'
import { BoardRow, PlaceLine } from './board'
import { DetailBar, HideButton, ListBar, LOOK, PanelHide } from '../components/panelbar'
import { NAME } from '../data/brand'
import { PlaceKit } from '../place/kit'
import { MarkKit } from '../place/markkit'
import { Sheet } from '../components/sheet'
import { PEEK, type Rest } from '../app/panels'
import { PanelKit } from '../place/panelkit'

/* The component kit (audit D2): every shared component, in each of its states, live. Open any page with ?kit. The switch at the
   top shows the kit in the dark theme, the light theme, or both side by side (each in its own frame, as a theme is set on the
   root). Each part here is the same component the pages use, fed sample data. ?kit&theme=light&solo is one theme alone. */
const WIRES: [string, string][] = [
  ['emb', 'Embassy drawdown'],
  ['adv', 'Advisories raised'],
  ['air', 'Airliners thin out'],
  ['tank', 'Tankers forward'],
  ['asp', 'Airspace closed'],
  ['sea', 'Sea firing warnings'],
  ['wave', 'Strike waves'],
  ['base', 'Bases emptying'],
]
/* one theatre for each thing a row can say */
const row = (
  id: string,
  name: string,
  level: Level,
  state: WarnState,
  p: number,
  [last4, usual4]: [number, number],
  now: BriefTheatre['now'],
  tellsOn = 0,
) =>
  ({
    id,
    name,
    level,
    levelFrom: 'warning',
    warning: { state, p, by: 'attacks', what: null, last4, usual4 },
    months: [9, 12, 11, 8, 14, 10, 12, 9, 13, 11, 10, 12, 14, 11, 12, last4 / 20, last4 / 12, last4 / 9],
    now,
    tellsOn,
  }) as BriefTheatre
const ROWS = [
  row('kit-a', 'Yemen', 'Critical', 'flaring', 0, [1899, 221], 'war', 1),
  row('kit-b', 'Thailand and Cambodia', 'Elevated', 'warning', 0.22, [8, 15], 'tension'),
  row('kit-c', 'Afghanistan and Pakistan', 'Watch', 'watch', 0.06, [357, 501], 'war'),
  row('kit-d', 'Lebanon', 'Normal', 'steady', 0.01, [210, 227], 'strikes', 2),
  row('kit-e', 'Korea', 'Normal', 'steady', 0.01, [3, 0], null),
  row('kit-f', 'Taiwan Strait', 'Normal', 'steady', 0.01, [0, 0], null),
]
const DAYS = ['Thu 26', 'Fri 27', 'Sat 28', 'Sun 29', 'Mon 30', 'Tue 1', 'Today']
/* a sheet over a piece of screen, which rests where it is left */
function SheetSample({ at }: { at: Rest }) {
  const [rest, setRest] = useState(at),
    [peek, setPeek] = useState(PEEK)
  return (
    <div className="relative h-[340px] overflow-clip rounded-r3 border border-line bg-bg">
      <Sheet at={rest} onRest={setRest} h={340} peek={peek} onPeek={setPeek}>
        <div data-phone-scroll className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          <div data-peek className="px-4 pb-2">
            <p className="eyebrow">Theatre and country, Middle East</p>
            <p className="mt-1 text-xl font-medium leading-tight tracking-tight">Yemen</p>
            <p className="mt-1 text-xs text-fg2">Conflict under way</p>
          </div>
          {Array.from({ length: 8 }, (_, i) => (
            <p key={i} className="border-t border-line px-4 py-3 text-xs text-fg2">
              Row {i + 1}
            </p>
          ))}
        </div>
      </Sheet>
    </div>
  )
}
export default function Kit() {
  const [lit, setLit] = useState<string[]>(['air'])
  const tells: Tell[] = WIRES.map(([id, name]) => ({
    id,
    name,
    on: lit.includes(id),
    date: null,
    says: '',
    cases: '',
    record: null,
  }))
  const rows = Array.from({ length: 23 }, (_, i) => `Row ${i + 1}`)
  const p = usePager(rows, 5)
  const [day, setDay] = useState(DAYS.length - 1)
  const [open, setOpen] = useState(false)
  const [state, setState] = useState<string | null>(null)
  const [coach, setCoach] = useState(false)
  const [flip, setFlip] = useState(true)
  const [seg, setSeg] = useState<'a' | 'b'>('a')
  const q = new URLSearchParams(location.search),
    solo = q.has('solo')
  const [theme, setThemeState] = useState<'dark' | 'light' | 'both'>(() => {
    const t = q.get('theme')
    if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t
    return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'
  })
  const setTheme = (k: 'dark' | 'light' | 'both') => {
    setThemeState(k)
    if (k !== 'both') document.documentElement.dataset.theme = k
  }
  const [tab, setTab] = useState<'one' | 'two' | 'three'>('one'),
    [few, setFew] = useState<'Key' | 'All'>('Key')
  const pop = usePopover()
  const [failN, setFailN] = useState(0)
  const [grow, setGrow] = useState(3)
  const long = Array.from({ length: 200 }, (_, i) => `Signal ${i + 1}`)
  const go = () => {}
  const p1 = usePager(rows, 5),
    pLast = usePager(rows.slice(0, 7), 5)
  const SERIES = [20, 22, 25, 24, 30, 35, 33, 41, 46, 44, 52, 57]
  const part = 'flex min-h-[220px] flex-col gap-2 rounded-r3 border border-line bg-s1 p-4'
  const h = 'eyebrow'
  if (theme === 'both')
    return (
      <div className="flex h-full flex-col bg-bg text-fg">
        <div className="flex shrink-0 items-baseline justify-between gap-4 px-6 pb-2 pt-4">
          <h1 className="text-lg font-semibold">Component kit, both themes</h1>
          <Tabs
            variant="seg"
            label="Theme"
            value={theme}
            onChange={setTheme}
            tabs={[
              ['dark', 'Dark'],
              ['light', 'Light'],
              ['both', 'Both'],
            ]}
          />
        </div>
        <div className="grid min-h-0 flex-1 grid-cols-2 gap-px bg-line">
          {(['dark', 'light'] as const).map(t => (
            <iframe
              key={t}
              title={`The kit, ${t} theme`}
              src={`?kit&solo&theme=${t}`}
              className="h-full w-full border-0"
            />
          ))}
        </div>
      </div>
    )
  return (
    <div className="h-full overflow-y-auto bg-bg p-6 text-fg">
      <div className="mx-auto max-w-[1180px]">
        <div className="mb-4 flex items-baseline justify-between gap-4">
          <h1 className="text-lg font-semibold">Component kit</h1>
          <span className="flex items-center gap-4">
            {!solo && (
              <Tabs
                variant="seg"
                label="Theme"
                value={theme}
                onChange={setTheme}
                tabs={[
                  ['dark', 'Dark'],
                  ['light', 'Light'],
                  ['both', 'Both'],
                ]}
              />
            )}
            <a href="./" className="lnk text-xs">
              Back to {NAME}
            </a>
          </span>
        </div>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-3">
          <section className={part} aria-label="Pane">
            <h2 className={h}>1 · Pane</h2>
            <Pane
              title="Watched sites"
              aside="changed first"
              foot={<Keys items={[[['←', '→'], 'page']]} />}
              className="h-[170px]"
            >
              <p className="text-xs text-fg2">
                A titled box with an aside and a foot. Its body fills the rest and never grows the page.
              </p>
            </Pane>
          </section>

          <section className={part} aria-label="Pager and day stepper">
            <h2 className={h}>2 · Pager and day stepper</h2>
            <ul className="grid gap-1">
              {p.slice.map(r => (
                <li key={r} className="rounded-r1 bg-s2 px-2 py-1 text-xs">
                  {r}
                </li>
              ))}
            </ul>
            <Pager {...p} label="rows" dots keys />
            <div className="mt-1 flex items-center gap-2 text-xs">
              <button
                aria-label="Day before"
                disabled={day === 0}
                onClick={() => setDay(d => d - 1)}
                className="tap grid h-7 w-7 place-items-center rounded-r1 border border-line"
              >
                <ChevronLeft size={14} />
              </button>
              <span className="w-16 text-center">{DAYS[day]}</span>
              <button
                aria-label="Day after"
                disabled={day === DAYS.length - 1}
                onClick={() => setDay(d => d + 1)}
                className="tap grid h-7 w-7 place-items-center rounded-r1 border border-line"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          </section>

          <section className={part} aria-label="Drawer">
            <h2 className={h}>3 · Drawer</h2>
            <p className="text-xs text-fg2">
              Detail slides over the page from the side; Esc or the cross closes it and focus returns.
            </p>
            <button
              onClick={() => setOpen(true)}
              className="inline-flex h-8 self-start items-center rounded-r2 border border-line px-3 text-xs text-fg2 hover:bg-s2 hover:text-fg"
            >
              Open the drawer
            </button>
            <Drawer open={open} onClose={() => setOpen(false)} label="Sample signal">
              <div className="p-5">
                <div className="flex items-start justify-between">
                  <h2 className="text-lg font-semibold">A sample signal</h2>
                  <DrawerClose onClose={() => setOpen(false)} />
                </div>
                <p className="mt-2 text-xs text-fg2">The signal's history and source sit here.</p>
              </div>
            </Drawer>
          </section>

          <section className={part} aria-label="Light panel">
            <h2 className={h}>4 · Light panel</h2>
            <LightPanel
              tells={tells}
              small
              onPick={id => setLit(l => (l.includes(id) ? l.filter(x => x !== id) : [...l, id]))}
            />
            <p className="text-2xs text-fg3">Press a lamp to light it: a newly lit lamp pops once.</p>
          </section>

          <section className={part} aria-label="Scorecard tile">
            <h2 className={h}>5 · Scorecard tile</h2>
            <ScoreTile
              q="When a tripwire fired, did an event follow?"
              figure="39"
              unit="of 773"
              meaning="Firings followed by an event within 7 days."
            />
          </section>

          <section className={part} aria-label="Status bar filter">
            <h2 className={h}>6 · Status bar filter</h2>
            <StatusFilter
              label="Base state"
              value={state}
              onChange={setState}
              parts={[
                { k: 'fewer', n: 3, word: 'far fewer', tone: 'var(--crit)' },
                { k: 'more', n: 2, word: 'far more', tone: 'var(--z3)' },
                { k: 'once', n: 6, word: 'one pass differed', tone: 'var(--z2)' },
                { k: 'usual', n: 72, word: 'as usual', tone: 'var(--fg3)' },
                { k: 'none', n: 69, word: 'no recent pass', tone: 'var(--line2)', open: true },
              ]}
            />
            <p className="text-2xs text-fg3">Filter: {state || 'all'}</p>
            <StatusBar st={{ ok: 30, collecting: 4, error: 2 }} />
          </section>

          <section className={part} aria-label="Coach mark">
            <h2 className={h}>7 · Coach mark</h2>
            <p className="text-xs text-fg2">The tour points at one part at a time, with Back, Next and a close.</p>
            <button
              data-kit-coach
              onClick={() => setCoach(true)}
              className="inline-flex h-8 self-start items-center rounded-r2 bg-sel px-3 text-xs font-medium text-selink"
            >
              Show a coach mark
            </button>
            {coach && (
              <CoachMark
                target="[data-kit-coach]"
                step={1}
                of={1}
                title="This button"
                body="A coach mark names what it points at in one line."
                onNext={() => setCoach(false)}
                onClose={() => setCoach(false)}
                last
              />
            )}
          </section>
        </div>

        <h2 className="mb-2 mt-6 eyebrow">Shared components, every state</h2>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(340px,1fr))] gap-3">
          <section className={part} aria-label="Tab bar">
            <h2 className={h}>8 · Tab bar</h2>
            <span className="k text-2xs text-fg3">line: page and dossier tabs, with counts</span>
            <Tabs
              id="kit-line"
              label="Line tabs"
              value={tab}
              onChange={setTab}
              tabs={[
                ['one', 'Past', 12],
                ['two', 'Model'],
                ['three', 'Method'],
              ]}
            />
            <span className="k text-2xs text-fg3">seg, medium and small</span>
            <Tabs
              variant="seg"
              className="self-start"
              label="Segments"
              value={seg}
              onChange={setSeg}
              tabs={[
                ['a', 'Closest to Watch'],
                ['b', 'By region'],
              ]}
            />
            <Tabs
              variant="seg"
              size="sm"
              className="self-start"
              label="Small segments"
              value={seg}
              onChange={setSeg}
              tabs={[
                ['a', 'Radar'],
                ['b', 'Optical'],
              ]}
            />
            <span className="k text-2xs text-fg3">seg, with counts</span>
            <Tabs
              variant="seg"
              size="sm"
              className="self-start"
              label="Segments with counts"
              value={few}
              onChange={setFew}
              tabs={[
                ['Key', 'Key', 4],
                ['All', 'All', 31],
              ]}
            />
            <span className="k text-2xs text-fg3">a switch, medium and small; a place that is followed</span>
            <button
              type="button"
              role="switch"
              aria-checked={flip}
              aria-label="Switches"
              onClick={() => setFlip(!flip)}
              className="tap flex items-center gap-4 self-start text-fg"
            >
              <SwitchLook on={flip} />
              <SwitchLook on={flip} size="sm" />
              <Kept on={flip} size={16} />
            </button>
            <span className="k text-2xs text-fg3">a count, which rolls to its new value</span>
            <button
              type="button"
              onClick={() => setFlip(!flip)}
              className="num tap self-start text-xl font-medium leading-none tracking-tight text-fg"
            >
              <Count n={flip ? 1204 : 87} />
            </button>
          </section>

          <section className={part} aria-label="Sparkline">
            <h2 className={h}>9 · Sparkline</h2>
            <div className="grid grid-cols-[90px_1fr] items-center gap-x-3 gap-y-2 text-2xs text-fg3">
              <span>area</span>
              <Spark v={SERIES} w={96} h={24} />
              <span>line, marked dot</span>
              <Spark v={SERIES} w={80} h={20} variant="line" stroke="var(--fg3)" dot="var(--z2)" />
              <span>trend, Watch line</span>
              <Spark v={[...SERIES, 58]} w={50} h={16} variant="trend" />
              <span>trend, no line</span>
              <Spark v={SERIES} w={50} h={16} variant="trend" rule={false} />
              <span>band, fills box</span>
              <Spark
                v={[0.2, -0.4, 0.6, 1.4, 2.1, 1.2]}
                w="fill"
                h={48}
                variant="line"
                band={[-1, 1]}
                dot="var(--crit)"
                label="Sample radar reading"
              />
              <span>too few points</span>
              <span className="flex items-center gap-2">
                <Spark v={[3]} w={60} h={16} />
                <span>draws nothing</span>
              </span>
            </div>
          </section>

          <section className={part} aria-label="Popover">
            <h2 className={h}>10 · Popover</h2>
            <p className="text-xs text-fg2">
              panel: opens under its button; Esc, Back or a press outside closes it. card: a term's explanation, on
              hover or focus.
            </p>
            <div ref={pop.box} className="relative self-start">
              <button
                ref={pop.btn}
                onClick={pop.toggle}
                aria-expanded={pop.open}
                aria-haspopup="dialog"
                className={`${BTN.quiet} self-start`}
              >
                {pop.open ? 'Close the panel' : 'Open a panel'}
              </button>
              <Popover open={pop.open} label="Sample panel" side="left" width={300} dismiss={pop}>
                <div className="px-4 py-3">
                  <h3 className="text-sm font-medium">A sample panel</h3>
                  <p className="mt-1 text-xs text-fg2">
                    Data health, What changed and the map's layers all open in this.
                  </p>
                </div>
              </Popover>
            </div>
            <p className="text-xs text-fg2">
              A term with a card: <Explain k="unusual" />
            </p>
          </section>

          <section className={part} aria-label="Buttons and links">
            <h2 className={h}>11 · Buttons and links</h2>
            <span className="k text-2xs text-fg3">main, quiet, disabled, focused; an arrow, an icon alone</span>
            <div className="flex flex-wrap items-center gap-2">
              <button className={BTN.main}>Main</button>
              <button className={BTN.quiet}>Quiet</button>
              <button disabled className={BTN.quiet}>
                Disabled
              </button>
              <span className={`${BTN.quiet} outline outline-2 outline-offset-2 outline-sel`}>Focused</span>
              <button aria-label="Next" className={BTN.step}>
                <ChevronRight size={14} aria-hidden />
              </button>
              <button aria-label="Close" className={BTN.icon}>
                <X size={16} aria-hidden />
              </button>
            </div>
            <span className="k text-2xs text-fg3">a chip at rest and chosen, and small; a menu; a field</span>
            <div className="flex flex-wrap items-center gap-2">
              <button aria-pressed={flip} onClick={() => setFlip(!flip)} className={chip(flip)}>
                Chip
              </button>
              <button aria-pressed={!flip} onClick={() => setFlip(!flip)} className={chip(!flip)}>
                Chosen
              </button>
              <button aria-pressed={flip} onClick={() => setFlip(!flip)} className={chip(flip, 'sm')}>
                Small
              </button>
              <Select label="A menu" value={seg} on={seg === 'b'} onChange={v => setSeg(v as 'a' | 'b')}>
                <option value="a">Every place</option>
                <option value="b">One place</option>
              </Select>
              <Field label="A field" placeholder="Find a place by name" className="w-[220px]" />
            </div>
            <p className="text-xs">
              <a href="#kit" className="lnk">
                A link
              </a>{' '}
              ·{' '}
              <a href="https://example.org/" className="lnk" target="_blank" rel="noreferrer">
                An outside link
              </a>
            </p>
            <Door to={{ v: 'record' }} go={go} label="A door to another page" sub="with a line under it" />
            <JumpChips
              label="Jump to"
              items={[
                ['kit-a', 'First'],
                ['kit-b', 'Second'],
              ]}
            />
            <More more={grow} onClick={() => setGrow(0)} />
            <Keys
              items={[
                [['←', '→'], 'move'],
                [['Esc'], 'close'],
              ]}
            />
          </section>

          <section className={part} aria-label="Levels and marks">
            <h2 className={h}>12 · Levels and marks</h2>
            <div className="flex flex-wrap gap-2">
              {(['Normal', 'Watch', 'Elevated', 'Critical'] as Level[]).map(l => (
                <LevelChip key={l} level={l} warning />
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {(['Normal', 'Watch', 'Elevated', 'Critical'] as Level[]).map(l => (
                <LevelChip key={l} level={l} chance={0.16} />
              ))}
            </div>
            <Strip h={Array.from({ length: 60 }, (_, i) => (i % 9) / 4)} />
            <div className="flex items-center gap-3 text-2xs">
              <span className="grid h-6 min-w-6 place-items-center rounded-r1 bg-z3 px-1 font-mono text-on-z3">7</span>
              <span className="text-fg3">a figure on a z3 square (on-z3 ink)</span>
            </div>
          </section>

          <section className={part} aria-label="Tiles and blocks">
            <h2 className={h}>13 · Tiles and blocks</h2>
            <Tile title="Air picture" aside="last 24 hours">
              <p className="text-xs text-fg2">A tile with data.</p>
            </Tile>
            <Tile title="Sites" empty="No site changed this week." />
            <Facts
              items={[
                ['42', 'signals'],
                ['3', 'lit'],
                ['7 d', 'window'],
              ]}
            />
            <Block title="A block" aside="its aside">
              <p className="text-xs text-fg2">A block's body.</p>
            </Block>
            <Section title="A section" aside="aside">
              <p className="text-xs text-fg2">A section's body.</p>
            </Section>
          </section>

          <section className={part} aria-label="Opening sentence">
            <h2 className={h}>14 · Opening sentence</h2>
            <Opening
              sentence="Three theatres read above Watch today; Taiwan rose the most."
              how="The sentence is written from the data each run. The rows under it are sorted by how far each signal sits from its usual."
            />
            <Note>A note: a short aside under a part.</Note>
          </section>

          <section className={part} aria-label="Loading, empty and failed">
            <h2 className={h}>15 · Loading, empty and failed</h2>
            <Skeleton lines={2} />
            <div className="h-[90px] overflow-hidden rounded-r2 border border-line">
              <Shape kind="rows" n={3} />
            </div>
            <Failed
              what="the sample"
              error={new Error(`HTTP 503 (try ${failN + 1})`)}
              retry={() => setFailN(n => n + 1)}
              className="m-0"
            />
          </section>

          <section className={part} aria-label="Pager states">
            <h2 className={h}>16 · Pager states</h2>
            <span className="text-2xs text-fg3">first page</span>
            <Pager {...p1} label="rows" />
            <span className="text-2xs text-fg3">a single short page</span>
            <Pager {...pLast} label="rows" />
          </section>

          <section className={part} aria-label="Long list">
            <h2 className={h}>17 · Long list</h2>
            <div className="flex h-[170px] flex-col">
              <VList
                items={long}
                rowH={28}
                phone={false}
                label="Sample long list"
                className="min-h-0 flex-1"
                keyOf={x => x}
                head={<div className="bg-s1 px-2 py-1 text-2xs text-fg3">200 rows; only those in view are drawn</div>}
                row={x => (
                  <button
                    type="button"
                    className="flex h-[28px] w-full items-center border-t border-line px-2 text-left text-xs hover:bg-s2"
                  >
                    {x}
                  </button>
                )}
              />
            </div>
          </section>
          <section className={part} aria-label="World's list">
            <h2 className={h}>18 · World's list</h2>
            <span className="text-2xs text-fg3">a theatre, from flaring up to steady, then a country</span>
            <div className="@container -mx-4 flex flex-col">
              {ROWS.map((t, i) => (
                <BoardRow
                  key={t.id}
                  t={t}
                  i={i}
                  rise={false}
                  on={i === 1}
                  at={false}
                  go={() => {}}
                  day={null}
                  parts={t.warning?.state !== ROWS[i + 1]?.warning?.state}
                />
              ))}
              <PlaceLine
                p={{ k: 'c', id: 'ssd', n: 'South Sudan', now: 'strikes', lv: 'Critical', ch: 0.31, sc: 66 }}
                by="danger"
                on={false}
                at={false}
                go={() => {}}
                flow={false}
              />
            </div>
          </section>
          <section className={`${part} max-[899px]:hidden`} aria-label="World's panels">
            <h2 className={h}>19 · World's panels</h2>
            <span className="text-2xs text-fg3">
              an open panel's head, then the bars closed panels leave: the list, the details on World's front, with a
              place open, and in a narrow window
            </span>
            <div className="-mx-4 bg-bg">
              <div className="p-3">
                <div className={`flex items-center justify-between rounded-r3 px-4 py-2 text-sm font-medium ${LOOK}`}>
                  What changed
                  <PanelHide.Provider value={{ side: 'detail', hide: () => {} }}>
                    <HideButton className="-mr-2" />
                  </PanelHide.Provider>
                </div>
              </div>
              <div className="relative h-[62px]">
                <ListBar line="1 flaring up, 3 warnings" show={() => {}} />
              </div>
              <div className="relative h-[62px]">
                <DetailBar at={{ name: 'What changed', line: '17 changes today' }} width={300} show={() => {}} />
              </div>
              <div className="relative h-[62px]">
                <DetailBar
                  at={{ name: 'Afghanistan and Pakistan', line: 'Warning 19%, 1.8× usual' }}
                  width={300}
                  show={() => {}}
                  back={() => {}}
                  step={{ what: 'theatre', prev: () => {}, next: null }}
                />
              </div>
              <div className="relative h-[74px]">
                <DetailBar
                  at={{ name: 'Afghanistan and Pakistan', line: 'Warning 19%, 1.8× usual' }}
                  width={220}
                  show={() => {}}
                  back={() => {}}
                />
              </div>
            </div>
          </section>
          <section className={part} aria-label="The phone's sheet">
            <h2 className={h}>20 · The phone's sheet</h2>
            <span className="text-2xs text-fg3">
              at its lowest, in the middle and at its highest; pull or tap the handle of each
            </span>
            {(['low', 'middle', 'high'] as const).map(at => (
              <SheetSample key={at} at={at} />
            ))}
          </section>
        </div>

        <PanelKit part={part} h={h} />
        <MarkKit part={part} h={h} />
        <PlaceKit part={part} h={h} />

        <h2 className="mb-2 mt-6 eyebrow">Small parts</h2>
        <div className="max-w-[720px] rounded-r3 border border-line bg-s1 px-4 [&>div]:flex [&>div]:flex-wrap [&>div]:items-center [&>div]:gap-3 [&>div]:border-t [&>div]:border-line [&>div]:py-3 [&>div:first-child]:border-0 [&_.k]:w-[120px] [&_.k]:shrink-0 [&_.k]:text-2xs [&_.k]:text-fg3">
          <div>
            <span className="k">Type scale</span>
            {(['2xs', 'xs', 'sm', 'md', 'lg', 'xl', '2xl'] as const).map(s => (
              <span key={s} style={{ fontSize: `var(--text-${s})` }}>
                {s}
              </span>
            ))}
          </div>
          <div>
            <span className="k">Surfaces</span>
            {['bg', 's1', 's2', 's3'].map(c => (
              <i
                key={c}
                className="h-6 w-10 rounded-r1 border border-line"
                style={{ background: `var(--${c})` }}
                title={c}
              />
            ))}
            <span className="text-2xs text-fg3">hairline</span>
            <i className="h-6 w-10 rounded-r1 border border-line" />
            <span className="text-2xs text-fg3">control edge</span>
            <i className="h-6 w-10 rounded-r1 border border-edge" />
          </div>
          <div>
            <span className="k">Ink</span>
            {['fg', 'fg2', 'fg3'].map(c => (
              <span key={c} className={`text-${c}`}>
                {c}
              </span>
            ))}
            <span className="text-happened">happened</span>
            <span className="text-z2t">z2 text</span>
            <span className="text-z3t">z3 text</span>
            <span className="text-cool">cool</span>
          </div>
          <div>
            <span className="k">Level</span>
            {['z1', 'z2', 'z3', 'crit'].map(c => (
              <i key={c} className="h-4 w-8 rounded-r1" style={{ background: `var(--${c})` }} title={c} />
            ))}
          </div>
          <div>
            <span className="k">Now</span>
            <NowMark now="war" />
            <NowMark now="strikes" />
            <NowMark now="tension" />
            <NowMark now={null} />
          </div>
          <div>
            <span className="k">Evidence</span>
            {(['official', 'corroborated', 'single', 'claim'] as Grade[]).map(g => (
              <span key={g} className={gradeClass(g)}>
                {GRADE_WORD[g]}
              </span>
            ))}
          </div>
          <div>
            <span className="k">Tags</span>
            <Tag>Plain</Tag>
            <Tag mark="var(--z2)">Watch</Tag>
            <Tag mark="var(--z3)">Elevated</Tag>
          </div>
          <div>
            <span className="k">Segments</span>
            <Tabs
              variant="seg"
              label="Sample"
              value={seg}
              onChange={setSeg}
              tabs={[
                ['a', 'Closest to Watch'],
                ['b', 'By region'],
              ]}
            />
          </div>
          <div>
            <span className="k">Motion</span>
            <span className="text-2xs text-fg2">
              hover 120 ms · leave 180 · arrive 240 · travel 400 · one curve (.2,.8,.2,1)
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
