/* A long list that scrolls (audit U1): Signals (about 980 rows) and Record's past events used to page a handful at a time. Only the
   rows in view are in the page. On a laptop the list scrolls inside its own pane; on a phone it scrolls with the page, so the
   virtualizer reads the page's scroller and the list's offset in it. */
import { useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
import { ChevronDown } from 'lucide-react'
import { pinTop } from './pane'
import { Popover, usePopover } from './popover'
import type { Section } from '../data/sections'

export function VList<T>({
  items,
  rowH,
  phone,
  label,
  head,
  row,
  keyOf,
  measure = false,
  className = '',
  at,
  foot,
  sections,
}: {
  items: T[]
  rowH: number
  phone: boolean
  label: string
  /* the column header: it sticks at the top of the list as it scrolls */
  head?: ReactNode
  row: (item: T, i: number) => ReactNode
  keyOf: (item: T, i: number) => string
  /* rows of different heights are measured once drawn */
  measure?: boolean
  className?: string
  /* the index to keep in view, such as the open row as the arrow keys move it */
  at?: number
  /* under the last row, such as the button that adds more */
  foot?: ReactNode
  /* on a phone, whose list can run to dozens of screens: the parts the order makes (a letter, a level), each with the index of its
     first row. They pin above the list as buttons that jump there, and the one on show is marked. Rows must share one height. */
  sections?: Section[]
}) {
  const own = useRef<HTMLDivElement>(null),
    list = useRef<HTMLUListElement>(null),
    rail = useRef<HTMLElement>(null)
  const [margin, setMargin] = useState(0)
  const scroller = () => (phone ? (list.current?.closest('[data-phone-scroll]') as HTMLElement | null) : own.current)
  useLayoutEffect(() => {
    if (!phone) return
    const sc = scroller(),
      el = list.current
    if (!sc || !el) return
    const f = () => setMargin(el.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop)
    f()
    const ro = new ResizeObserver(f)
    ro.observe(sc)
    if (sc.firstElementChild) ro.observe(sc.firstElementChild)
    return () => ro.disconnect()
  }, [phone])
  const v = useVirtualizer({
    count: items.length,
    getScrollElement: scroller,
    estimateSize: () => rowH,
    overscan: 8,
    scrollMargin: phone ? margin : 0,
    getItemKey: i => keyOf(items[i], i),
  })
  useLayoutEffect(() => {
    if (at != null && at >= 0) v.scrollToIndex(at, { align: 'auto' })
  }, [at])
  const body = (
    <ul ref={list} aria-label={label} className="relative" style={{ height: v.getTotalSize() }}>
      {v.getVirtualItems().map(it => {
        const style: CSSProperties = {
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          transform: `translateY(${it.start - v.options.scrollMargin}px)`,
          height: measure ? undefined : it.size,
        }
        return (
          <li
            key={it.key}
            data-index={it.index}
            ref={measure ? v.measureElement : undefined}
            aria-setsize={items.length}
            aria-posinset={it.index + 1}
            style={style}
          >
            {row(items[it.index], it.index)}
          </li>
        )
      })}
    </ul>
  )
  if (phone && sections && sections.length > 1) {
    /* where a row meets the foot of the pinned buttons */
    const pinned = pinTop(scroller()) + (rail.current?.offsetHeight || 0)
    const first = Math.floor(((v.scrollOffset || 0) + pinned - margin) / rowH + 0.5)
    const on = sections.findLast(s => s.at <= Math.max(0, first)) || sections[0]
    const go = (s: Section) => scroller()?.scrollTo({ top: margin + s.at * rowH - pinned })
    /* letters: 26 buttons a finger can hit would cover the list, so they open from one */
    const letters = sections.every(s => s.label.length === 1)
    return (
      <div className={className}>
        <nav
          ref={rail}
          aria-label={`Jump down ${label}`}
          className="sticky top-[var(--ph,56px)] z-sticky -mx-3 flex flex-wrap gap-x-1 gap-y-3 border-b border-line bg-s1 px-3 py-2"
        >
          {letters ? (
            <Letters sections={sections} on={on} go={go} />
          ) : (
            sections.map(s => (
              <button
                key={s.label}
                type="button"
                aria-current={s === on ? 'true' : undefined}
                onClick={() => go(s)}
                className={`tap h-8 rounded-full border px-2 text-xs transition-colors duration-hover ${s === on ? 'border-sel bg-sel font-medium text-selink' : 'border-edge text-fg2 hover:text-fg'}`}
              >
                {s.label} <span className={`num font-normal ${s === on ? '' : 'text-fg3'}`}>{s.n}</span>
              </button>
            ))
          )}
        </nav>
        {body}
        {foot}
      </div>
    )
  }
  if (phone)
    return (
      <div className={className}>
        {head && <div className="sticky top-[var(--ph,56px)] z-sticky bg-s1">{head}</div>}
        {body}
        {foot}
      </div>
    )
  return (
    <div ref={own} data-keep-scroll className={`scroll-thin min-h-0 flex-1 overflow-y-auto ${className}`}>
      {head && <div className="sticky top-0 z-sticky bg-s1">{head}</div>}
      {body}
      {foot}
    </div>
  )
}

/* the letters of a list sorted by name: one button that says which letter is on show, and opens them all at a finger's size */
function Letters({ sections, on, go }: { sections: Section[]; on: Section; go: (s: Section) => void }) {
  const pop = usePopover()
  return (
    <div ref={pop.box}>
      <button
        ref={pop.btn}
        type="button"
        aria-expanded={pop.open}
        aria-haspopup="dialog"
        onClick={pop.toggle}
        className="tap flex h-8 items-center gap-2 rounded-full border border-edge pl-1 pr-3 text-xs text-fg2"
      >
        <span className="grid h-6 w-6 place-items-center rounded-full bg-sel font-medium text-selink">{on.label}</span>
        Go to a letter
        <ChevronDown size={14} aria-hidden className="text-fg3" />
      </button>
      <Popover open={pop.open} label="Go to a letter" variant="anchor" phone dismiss={pop} focusPanel>
        <div className="grid grid-cols-7 p-1">
          {sections.map(s => (
            <button
              key={s.label}
              type="button"
              aria-current={s === on ? 'true' : undefined}
              onClick={() => {
                pop.close()
                go(s)
              }}
              className={`h-11 rounded-r2 text-sm transition-colors duration-hover ${s === on ? 'bg-sel font-medium text-selink' : 'text-fg hover:bg-s2'}`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </Popover>
    </div>
  )
}
