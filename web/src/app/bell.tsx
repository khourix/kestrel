import { useMemo, useState } from 'react'
import { Popover, usePopover } from '../components/popover'
import { Tabs } from '../components/ui'
import {
  Bell,
  Satellite,
  Flame,
  ShieldAlert,
  FileText,
  Plane,
  Anchor,
  TrendingUp,
  TriangleAlert,
  MapPin,
  Info,
  Ship,
} from 'lucide-react'
import { Glyph } from '../components/glyph'
import {
  ago,
  daysBetween,
  parseGen,
  feedDetail,
  hazardWord,
  isKey,
  type Brief,
  type FeedItem,
  type LiveMap,
  type Route,
} from '../data/data'
import { feedRoute } from '../pages/views'

/* The bell: the week's changes from the same stream as What changed (contract.tier), newest first, with live alerts on top
   (emergency squawks, incidents at sea). It opens a panel over any page, so looking at the news never leaves the page you were on.
   Only key changes and live alerts from the last 48 hours that have not been seen count on the badge, so it stays small enough to
   mean something. Opening the panel shows them, so it marks them read in this browser; their dots stay until it closes. */

type Kind = FeedItem['kind'] | 'air' | 'sea'
type Note = {
  id: string
  kind: Kind
  date: string
  theatre: string
  title: string
  detail: string
  to: Route
  live?: boolean
  key: boolean
  hazard?: string // an official alert's hazard, for its glyph
  where?: string // an official alert's place, in place of a theatre
}
/* each kind keeps the colour its mark has on the 30-day timeline and the map: tripwires and levels amber, bases and heat orange,
   official steps grey, a report at sea ivory (what happened, as the map's Reports). An emergency squawk is an alarm, so red, always
   with its words. */
const KIND: Record<Kind, [typeof Bell, string, string]> = {
  tell: [ShieldAlert, 'var(--z2)', 'Tripwires'],
  base: [Satellite, 'var(--z3)', 'Sites'],
  fire: [Flame, 'var(--z3)', 'Heat'],
  official: [FileText, 'var(--fg2)', 'Official'],
  level: [TrendingUp, 'var(--z2)', 'Levels'],
  alert: [TriangleAlert, 'var(--fg2)', 'Official alerts'],
  attack: [Ship, 'var(--happened)', 'Ship attacks'],
  place: [MapPin, 'var(--fg2)', 'Places'],
  method: [Info, 'var(--fg2)', 'Method'],
  air: [Plane, 'var(--crit)', 'Live'],
  sea: [Anchor, 'var(--happened)', 'Live'],
}
const TABS = ['Key', 'All'] as const
const KEY = 'ww-read'
const load = (): Set<string> => {
  try {
    return new Set(JSON.parse(localStorage.getItem(KEY) || '[]'))
  } catch {
    return new Set()
  }
}
const save = (s: Set<string>) => {
  try {
    localStorage.setItem(KEY, JSON.stringify([...s].slice(-600)))
  } catch {
    /* private mode: nothing kept */
  }
}

function notes(brief: Brief, live?: LiveMap): Note[] {
  const now = parseGen(brief.generated)
  const out: Note[] = []
  for (const a of live?.squawks || [])
    out.push({
      id: `sq:${a.hex || a.call}:${a.sq}`,
      kind: 'air',
      date: brief.generated.slice(0, 10),
      theatre: a.th || '',
      live: true,
      title: `Emergency squawk ${a.sq}${a.call ? `: ${a.call}` : ''}`,
      detail: [a.t, a.o || a.ct].filter(Boolean).join(' · ') || 'Seen on ADS-B at the last run',
      to: a.th ? { v: 'theatre', id: a.th, tab: 'ground' } : { v: 'map' },
      key: true,
    })
  for (const x of live?.incidents || [])
    if (x.d && daysBetween(now, x.d) <= 7)
      out.push({
        id: `inc:${(x.t || '').slice(0, 60)}`,
        kind: 'sea',
        date: x.d.slice(0, 10),
        theatre: x.th || '',
        title: x.t || 'Incident at sea',
        detail: [x.src, x.loc].filter(Boolean).join(' · '),
        to: x.th ? { v: 'theatre', id: x.th, tab: 'ground' } : { v: 'map' },
        key: false,
      })
  for (const f of brief.feed)
    if (daysBetween(now, f.date) <= 7)
      out.push({
        id: `${f.date.slice(0, 10)}|${f.theatre}|${f.kind}|${f.title}${f.where ? '|' + f.where : ''}`,
        kind: f.kind,
        hazard: f.hazard,
        where: f.where,
        date: f.date,
        theatre: f.theatre,
        title: f.title,
        detail: (hazardWord(f) ? hazardWord(f) + ' · ' : '') + feedDetail(f.detail),
        to: feedRoute(f, brief),
        key: isKey(f),
      })
  return out.sort((a, b) => Number(!!b.live) - Number(!!a.live) || b.date.localeCompare(a.date))
}

/* all: the way on from the panel, What changed on World, with every filter and the days before this week */
export function NotificationBell({
  brief,
  live,
  go,
  phone = false,
  all: openAll,
  needLive,
}: {
  brief: Brief
  live?: LiveMap
  go: (r: Route) => void
  phone?: boolean
  all?: () => void
  needLive?: () => void // squawks and reports at sea come with the live map data, which only some pages load
}) {
  const now = parseGen(brief.generated)
  const all = useMemo(() => notes(brief, live), [brief, live])
  const [read, setRead] = useState(load)
  /* what was read before the panel opened: the dots go by it while the panel is open */
  const [before, setBefore] = useState(read)
  const pop = usePopover(),
    { open, setOpen, box } = pop // Back closes the list first (proposal 26)
  const [tab, setTab] = useState<(typeof TABS)[number]>('Key')
  const fresh = (n: Note) => n.live || daysBetween(now, n.date) <= 1
  const unread = all.filter(n => n.key && fresh(n) && !read.has(n.id)).length
  const toggle = () => {
    if (!open) {
      needLive?.()
      setBefore(read)
      const s = new Set(read)
      all.forEach(n => s.add(n.id))
      setRead(s)
      save(s)
    }
    setOpen(!open)
  }
  const tabs = TABS
  const list = all.filter(n => tab === 'All' || n.key)
  const name = (id: string) =>
    (brief.theatres.find(t => t.id === id) ?? brief.newer?.find(t => t.id === id))?.name || ''
  const groups: [string, Note[]][] = [
    ['Last 48 hours', list.filter(fresh)],
    ['Earlier this week', list.filter(n => !fresh(n))],
  ]
  const btn = phone
    ? "relative grid h-9 w-9 place-items-center after:absolute after:-inset-[5px] after:content-[''] rounded-full border border-line bg-[color-mix(in_oklab,var(--s1)_92%,transparent)]"
    : 'grid h-8 w-8 place-items-center rounded-full border border-line bg-panel/80 text-fg2 backdrop-blur-md hover:text-fg'
  return (
    <div ref={box} className={phone ? '' : 'pointer-events-auto relative'}>
      <button
        ref={pop.btn}
        onClick={toggle}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={unread ? `What changed, ${unread} new` : 'What changed'}
        className={`${btn} relative`}
      >
        <Bell size={phone ? 16 : 15} />
        {unread > 0 && (
          <span className="num absolute -right-1 -top-1 grid h-[17px] min-w-[17px] place-items-center rounded-full bg-sel px-1 text-2xs font-semibold leading-none text-selink">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </button>
      <Popover open={open} label="What changed" phone={phone} width={440} dismiss={pop}>
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div>
            <div className="text-sm font-medium">What changed</div>
            <div className="text-2xs text-fg3">
              This week, newest first. A dot marks what is new since you last looked.
            </div>
          </div>
        </div>
        <div className="shrink-0 border-b border-line px-3 py-2">
          <Tabs
            variant="chip"
            label="Show"
            value={tab}
            onChange={setTab}
            tabs={tabs.map(t => [t, t, t === 'All' ? all.length : all.filter(n => n.key).length] as const)}
          />
        </div>
        <div className="scroll-thin min-h-0 flex-1 overflow-y-auto pb-2">
          {list.length === 0 && (
            <p className="px-4 py-6 text-xs text-fg3">
              {tab === 'Key'
                ? 'No key change this week: no ship attack, tripwire, change of early warning, site changed on two passes or raised advice.'
                : 'Nothing new this week: no tripwire, site change, unusual fire, official step or live alert.'}
            </p>
          )}
          {groups.map(
            ([g, L]) =>
              L.length > 0 && (
                <div key={g}>
                  <div className="eyebrow px-4 pb-1 pt-3">{g}</div>
                  <ul className="px-2">
                    {L.map(n => {
                      const [I, tone] = KIND[n.kind] ?? KIND.official,
                        isNew = fresh(n) && !before.has(n.id)
                      return (
                        <li key={n.id}>
                          <button
                            onClick={() => {
                              setOpen(false)
                              go(n.to)
                            }}
                            className="flex w-full items-start gap-3 rounded-r3 px-2 py-2 text-left hover:bg-hover"
                          >
                            <span
                              className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-r2 border border-line"
                              style={{ color: tone }}
                            >
                              {n.hazard ? <Glyph kind={n.hazard} size={14} className="" /> : <I size={14} />}
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className="block text-xs leading-snug text-fg">
                                {isNew && (
                                  <i
                                    className="mr-2 inline-block h-1.5 w-1.5 -translate-y-px rounded-full bg-sel align-middle"
                                    aria-label="new"
                                  />
                                )}
                                {(n.where || name(n.theatre)) && (
                                  <b className="font-medium">{n.where || name(n.theatre)} · </b>
                                )}
                                {n.title}
                              </span>
                              <span className="block text-2xs text-fg3">{n.detail}</span>
                            </span>
                            <span className="num shrink-0 pt-0.5 text-2xs text-fg3">
                              {n.live ? 'Now' : ago(now, n.date)}
                            </span>
                          </button>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              ),
          )}
        </div>
        {openAll && (
          <button
            onClick={() => {
              setOpen(false)
              openAll()
            }}
            className="min-h-10 shrink-0 border-t border-line px-4 text-left text-xs font-medium text-fg hover:bg-hover max-[899px]:min-h-11"
          >
            All changes, on World
          </button>
        )}
      </Popover>
    </div>
  )
}
