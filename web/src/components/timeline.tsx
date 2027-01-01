/* The last 30 days under the globe (docs/DESIGN.md, "The timeline"): five rows of dots, one to a day, each growing with what was recorded.
   It is also the way to a past day (app/replay.tsx): a click or a drag across the days, the arrow keys, or play, which runs through the
   month and ends on today. th: one theatre's events only. fold: over the globe it folds to one row, with the days as bars of everything
   together, and without them where there is no room. inline: in the phone's column. */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { ChevronLeft, ChevronRight, PanelBottomClose, PanelBottomOpen, Pause, Play } from 'lucide-react'
import { boardTheatres, short, shortDate, type Brief } from '../data/data'
import { eventRows, last30, perDay, type Counted } from '../data/events'
import { ChartTable } from './charttable'
import { useArrowKeys } from './pane'

/* the kind, its row's name, its colour, and one or more of it in words */
const LANES: [Counted, string, string, string, string][] = [
  ['attack', 'Ships attacked', 'var(--happened)', 'ship attacked', 'ships attacked'],
  ['base', 'Sites changed', 'var(--z3)', 'site changed', 'sites changed'],
  ['tell', 'Tripwires', 'var(--z2)', 'tripwire fired', 'tripwires fired'],
  [
    'fire',
    'Unusual heat',
    'color-mix(in srgb, var(--z3) 60%, var(--s1))',
    'place with unusual heat',
    'places with unusual heat',
  ],
  ['alert', 'Official alerts', 'var(--fg2)', 'official alert', 'official alerts'],
]
const DAY = 900
/* px across: one event, and the most in its row. A row where little happens keeps its dots small. */
const LEAST = 4,
  MOST = 12,
  FULL = 4
const dot = (n: number, most: number) => LEAST + (MOST - LEAST) * Math.sqrt(n / Math.max(FULL, most))
const longDay = (d: string) =>
  new Date(d + 'T12:00Z')
    .toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
    .replace(',', '')

export function Timeline({
  brief,
  day,
  setDay,
  inline = false,
  th = null,
  fold,
}: {
  brief: Brief
  day: string | null
  setDay: (d: string | null) => void
  inline?: boolean
  th?: string | null
  fold?: { open: boolean; toggle: () => void; days: boolean }
}) {
  const days = useMemo(() => last30(brief), [brief]),
    LAST = days.length - 1
  const { counts, all } = useMemo(() => {
    const feed = th ? brief.feed.filter(f => f.theatre === th) : brief.feed,
      by = new Map<string, number>()
    for (const r of eventRows(feed)) by.set(r.day, (by.get(r.day) ?? 0) + 1)
    return { counts: LANES.map(([k]) => perDay(feed, k, days)), all: days.map(d => by.get(d) ?? 0) }
  }, [brief.feed, th, days])
  /* heat before heatFrom is not kept: its dots are left out and the day says so */
  const heatFrom = brief.replay?.heatFrom ?? null,
    noHeat = (i: number) => !!heatFrom && days[i] < heatFrom
  const at = day ? days.indexOf(day) : LAST,
    none = !all.some(Boolean)
  const name = th && short(boardTheatres(brief).find(t => t.id === th)?.name ?? '')
  const title = `Last 30 days${name ? `, ${name}` : ''}`

  /* ---- choosing a day. The last one is today, which is live. */
  const strip = useRef<HTMLDivElement>(null),
    drag = useRef<{ x: number; y: number; on: boolean } | null>(null)
  const [playing, setPlaying] = useState(false),
    [over, setOver] = useState<number | null>(null)
  const pick = (k: number) => {
    const i = Math.max(0, Math.min(LAST, k))
    setDay(i === LAST ? null : days[i])
  }
  const step = (k: number) => {
    setPlaying(false)
    pick(k)
  }
  const now = useRef({ at, pick })
  now.current = { at, pick }
  useEffect(() => {
    if (!playing) return
    if (now.current.at >= LAST) now.current.pick(0)
    const next = setInterval(() => {
      const n = now.current.at + 1
      if (n >= LAST) setPlaying(false)
      now.current.pick(n)
    }, DAY)
    /* Escape stops the run where it is; a second one goes back to today (App.tsx) */
    const stop = (e: globalThis.KeyboardEvent) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      setPlaying(false)
    }
    document.addEventListener('keydown', stop, true)
    return () => {
      clearInterval(next)
      document.removeEventListener('keydown', stop, true)
    }
  }, [playing, LAST])
  useArrowKeys(
    !inline,
    () => step(at - 1),
    () => step(at + 1),
  )

  /* ---- a day in words: "2 ships attacked" */
  const said = (i: number): string[] => [
    ...LANES.flatMap(([, , , one, many], k) =>
      counts[k][i] ? [`${counts[k][i]} ${counts[k][i] === 1 ? one : many}`] : [],
    ),
    ...(noHeat(i) ? ['Heat not kept that far back'] : []),
  ]
  const nothing = name ? 'Nothing recorded here' : 'Nothing recorded'

  const fromX = (x: number) => {
    const r = strip.current!.getBoundingClientRect(),
      k = Math.floor(((x - r.left) / r.width) * days.length)
    return k >= 0 && k <= LAST ? k : null
  }
  /* one control: a slider over the days, all of it a place to press. The dots are a picture of them, not 30 small buttons. */
  const slider = {
    ref: strip,
    role: 'slider',
    tabIndex: 0,
    'aria-label': 'Day to show, last 30 days',
    'aria-valuemin': 1,
    'aria-valuemax': days.length,
    'aria-valuenow': at + 1,
    'aria-valuetext': `${at === LAST ? 'Today, ' : ''}${longDay(days[at])}: ${said(at).join(', ') || nothing}`,
    onKeyDown: (e: KeyboardEvent) => {
      const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: LAST }[e.key]
      if (to == null) return
      e.preventDefault()
      step(to)
    },
    /* a day is picked on a tap (lifted within 8 px of where it went down) or once a drag is clearly sideways; a swipe that starts here
       going up or down scrolls and picks nothing */
    onPointerDown: (e: PointerEvent) => {
      if (e.button) return
      setPlaying(false)
      drag.current = { x: e.clientX, y: e.clientY, on: false }
    },
    onPointerMove: (e: PointerEvent) => {
      if (e.pointerType === 'mouse') setOver(fromX(e.clientX))
      const g = drag.current
      if (!g) return
      const dx = Math.abs(e.clientX - g.x),
        dy = Math.abs(e.clientY - g.y)
      if (!g.on) {
        if (dy > 8 && dy >= dx) {
          drag.current = null
          return
        }
        if (dx <= 8 || dx <= dy * 1.5) return
        g.on = true
        ;(e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId)
      }
      const k = fromX(e.clientX)
      if (k != null && k !== at) pick(k)
    },
    onPointerUp: (e: PointerEvent) => {
      const g = drag.current,
        k = fromX(e.clientX)
      drag.current = null
      if (g && !g.on && Math.hypot(e.clientX - g.x, e.clientY - g.y) <= 8 && k != null) pick(k)
    },
    onPointerCancel: () => {
      drag.current = null
    },
    onPointerLeave: () => setOver(null),
    style: { gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` },
  } as const
  /* the day under the pointer, above it; a slider says the same to a screen reader */
  const tip = over != null && (
    <div
      aria-hidden
      data-day-tip
      className={`pointer-events-none absolute bottom-full z-raised mb-2 w-max max-w-[240px] rounded-r2 border border-line2 bg-[color-mix(in_oklab,var(--s1)_95%,transparent)] px-2 py-1 text-2xs leading-snug text-fg2 shadow-[var(--shadow)] ${over < days.length / 2 ? 'left-0' : 'right-0'}`}
      style={{
        [over < days.length / 2 ? 'left' : 'right']:
          `${((over < days.length / 2 ? over : LAST - over) / days.length) * 100}%`,
      }}
    >
      <b className="block text-xs font-medium text-fg">{over === LAST ? 'Today' : longDay(days[over])}</b>
      {(said(over).length ? said(over) : [nothing]).map(x => (
        <span key={x} className="block">
          {x}
        </span>
      ))}
    </div>
  )
  /* the outline on the day that is shown goes from day to day under the dots, which keep their place */
  const frame = (
    <i
      aria-hidden
      data-day-frame
      className="pointer-events-none absolute inset-y-0 left-0 rounded-r1 bg-s3 outline outline-1 outline-sel transition-transform duration-arrive ease-land"
      style={{ width: `${100 / days.length}%`, transform: `translateX(${at * 100}%)` }}
    />
  )
  /* a day, with a lighter ground under the pointer. What is after the day on show is faint. */
  const cell = (i: number) =>
    `relative rounded-r1 transition-opacity duration-leave ${i === over && i !== at ? 'bg-s3' : ''} ${day && i > at ? 'opacity-40' : ''}`

  /* ---- the head */
  const button =
    'tap grid h-7 min-w-7 place-items-center rounded-r1 border border-edge text-fg2 hover:border-fg3 hover:text-fg'
  const play = (
    <button
      onClick={() => setPlaying(p => !p)}
      aria-label={playing ? 'Stop at this day' : 'Play the month, a day at a time'}
      title={playing ? 'Stop at this day' : 'Play the month'}
      className={`tap grid shrink-0 place-items-center rounded-full bg-sel text-selink ${inline ? 'h-9 w-9' : 'h-7 w-7'}`}
    >
      {playing ? (
        <Pause size={12} fill="currentColor" aria-hidden />
      ) : (
        <Play size={12} fill="currentColor" className="translate-x-px" aria-hidden />
      )}
    </button>
  )
  /* the arrows keep their place under the pointer: Today appears to the left of the day, whose chip holds one width */
  const when = (
    <span className="flex shrink-0 items-center gap-2 text-2xs text-fg3">
      {day && (
        <button
          onClick={() => step(LAST)}
          aria-label="Today: back to the live day"
          className="tap min-h-7 rounded-r1 border border-sel bg-sel px-2 font-medium text-selink"
        >
          Today
        </button>
      )}
      <span
        className={`num inline-flex h-7 min-w-[104px] items-center justify-center rounded-full border px-3 text-2xs ${day ? 'border-line text-fg2' : 'border-line2 text-fg'}`}
      >
        {day ? shortDate(day) : `Today, ${shortDate(days[LAST])}`}
      </span>
      <button onClick={() => step(at - 1)} disabled={at === 0} aria-label="One day earlier" className={button}>
        <ChevronLeft size={13} aria-hidden />
      </button>
      <button onClick={() => step(at + 1)} disabled={at === LAST} aria-label="One day later" className={button}>
        <ChevronRight size={13} aria-hidden />
      </button>
      {fold && (
        <button
          onClick={fold.toggle}
          aria-expanded={fold.open}
          aria-label={fold.open ? 'Fold the timeline' : 'Open the timeline'}
          title={fold.open ? 'Fold the timeline' : 'Open the timeline'}
          className="tap grid h-7 min-w-7 place-items-center rounded-r1 text-fg2 hover:bg-s2 hover:text-fg"
        >
          {fold.open ? <PanelBottomClose size={16} aria-hidden /> : <PanelBottomOpen size={16} aria-hidden />}
        </button>
      )}
    </span>
  )

  if (fold && !fold.open) {
    const most = Math.max(1, ...all)
    return (
      <div data-tour="timeline" data-time="row" className="flex h-full items-center gap-3 px-3">
        {play}
        {!fold.days ? (
          <span className="flex-1" />
        ) : none ? (
          <span className="min-w-0 flex-1 truncate text-xs text-fg3">{nothing}</span>
        ) : (
          <div className="relative min-w-0 flex-1">
            {tip}
            <div
              {...slider}
              className="relative grid h-8 cursor-pointer touch-pan-y items-end rounded-r1 outline-offset-2"
            >
              {frame}
              {all.map((n, i) => (
                <span key={days[i]} aria-hidden className={`flex h-full items-end px-px ${cell(i)}`}>
                  <i
                    className={`block w-full rounded-r1 transition-colors duration-leave ${i === at ? 'bg-sel' : i === over ? 'bg-fg3' : 'bg-edge'}`}
                    style={{ height: n ? `${18 + (n / most) * 82}%` : 1 }}
                  />
                </span>
              ))}
            </div>
          </div>
        )}
        {when}
      </div>
    )
  }
  /* days between two dates under the dots, and the room for the rows' names */
  const gap = inline ? 14 : fold && !fold.days ? 10 : 7,
    names = inline ? 'w-[92px]' : 'w-[84px]'
  return (
    <div
      data-tour="timeline"
      data-time="open"
      className={
        inline ? '@container rounded-r3 border border-line bg-s2 px-3 pb-2 pt-2' : '@container h-full px-4 pt-2'
      }
    >
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="flex min-w-0 items-center gap-3">
          {play}
          {/* on a narrow strip the dates under it say as much */}
          <span
            className="min-w-0 truncate text-xs text-fg2 @max-[399px]:hidden"
            title={
              !th && brief.newer?.length
                ? `A past day shows ${brief.theatres.length} theatres: the ${brief.newer.length} newer ones have no record of past days yet.`
                : undefined
            }
          >
            {title}
          </span>
        </span>
        {when}
      </div>
      <div className="flex">
        <div className={`shrink-0 text-2xs text-fg2 ${names}`} aria-hidden>
          {LANES.map(([k, label]) => (
            <span key={k} className="flex h-[15px] items-center whitespace-nowrap leading-none">
              {label}
            </span>
          ))}
        </div>
        <div className="relative min-w-0 flex-1">
          {tip}
          <div {...slider} className="relative grid cursor-pointer touch-pan-y rounded-r1 outline-offset-2">
            {frame}
            {days.map((d, i) => (
              <div key={d} aria-hidden className={cell(i)}>
                {LANES.map(([k, , tone], row) => {
                  const n = counts[row][i],
                    size = n ? dot(n, Math.max(...counts[row])) : 2
                  return (
                    <span key={k} data-n={n || undefined} className="grid h-[15px] place-items-center">
                      {(n > 0 || !(k === 'fire' && noHeat(i))) && (
                        <i
                          className="block aspect-square max-w-full rounded-full transition-opacity duration-leave"
                          style={{
                            width: size,
                            background: n ? tone : 'var(--edge)',
                            opacity: n ? (i > at - 7 && i <= at ? 1 : 0.66) : 0.5,
                          }}
                        />
                      )}
                    </span>
                  )
                })}
              </div>
            ))}
          </div>
        </div>
      </div>
      {/* under the rows' names, the same numbers as a table; the dates beside it */}
      <div className="mt-1 flex items-center">
        <span className={`flex shrink-0 ${names}`}>
          <ChartTable
            label={title}
            head={['Day', ...LANES.map(l => l[1])]}
            rows={days
              .map((d, i): [string, ...(number | null)[]] => [
                i === LAST ? `Today, ${shortDate(d)}` : shortDate(d),
                ...LANES.map(([k], row) => (k === 'fire' && noHeat(i) ? null : counts[row][i])),
              ])
              .reverse()}
            note={heatFrom ? `Heat is kept from ${shortDate(heatFrom)}.` : undefined}
            phone={inline}
            flat
          />
        </span>
        <div
          className="grid min-w-0 flex-1 num text-2xs leading-none text-fg3"
          style={{ gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }}
          aria-hidden
        >
          {days.map((d, i) => (
            <span
              key={d}
              className={`whitespace-nowrap ${i === LAST ? 'text-right font-medium text-fg2' : ''}`}
              style={i === LAST ? { direction: 'rtl' } : undefined}
            >
              {i === LAST ? 'today' : i % gap === 0 && i < 25 ? shortDate(d) : ''}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
