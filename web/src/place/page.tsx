/* The frame of a page in World's right panel (docs/DESIGN.md, "The right panel"): a head that stays, with the way back and where this is;
   a title; a row that jumps to the page's sections, where there are more than three; and the sections, each one or more cards. The
   whole page is one scroll. On a phone it stands in the sheet over the globe, which scrolls it. A place's page also opens as a full
   briefing: the same page over the whole of World, with the globe behind its title and its cards in columns. */
import {
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
  type RefObject,
} from 'react'
import { useIsPresent } from 'motion/react'
import { ArrowLeft } from 'lucide-react'
import { cameFrom, goBack } from '../app/from'
import { calm, pinTop } from '../components/pane'
import { MapCredits } from '../components/credits'
import { BTN } from '../components/control'
import { FullButton, HideButton, PanelFull, PanelStep, StepButtons } from '../components/panelbar'
import { Glide } from '../components/glide'
import { CopyLink, Failed, Lnk } from '../components/ui'
import { PAGE_BAR_PHONE } from '../app/panels'
import type { Route } from '../data/data'

type Go = (r: Route) => void
export type SectionRow<K extends string> = readonly (readonly [K, string])[]

/* ---------------------------------------------------------------- the sections */
/* Which section is at the top of the view, and the ways to one: a press in the row, or the address the page was opened at. */
function useSections<K extends string>(
  keys: readonly K[],
  asked: K,
  anchor: string | undefined,
  phone: boolean,
  ready: boolean,
  full: boolean,
) {
  const box = useRef<HTMLDivElement>(null),
    row = useRef<HTMLElement>(null)
  const [at, setAt] = useState<K>(asked)
  const mine = useRef<K | null>(null)
  /* the section last pressed: the last ones may be too short to reach the top, so the press says which it is until the reader scrolls */
  const held = useRef<K | null>(null)
  const scroller = useCallback(
    () => (phone ? (box.current?.closest<HTMLElement>('[data-phone-scroll]') ?? null) : box.current),
    [phone],
  )
  const line = useCallback(
    (sc: HTMLElement) =>
      sc.getBoundingClientRect().top + (phone ? pinTop(sc) : 0) + (row.current?.offsetHeight ?? 0) + 12,
    [phone],
  )
  /* where a section begins: in a full briefing its cards stand in the page's own columns, and its first one says so */
  const spot = useCallback((key: K, card?: string) => {
    const el = box.current?.querySelector<HTMLElement>(card ? `[data-card="${card}"]` : `[data-sec="${key}"]`)
    return el && !el.getClientRects().length ? (el.firstElementChild as HTMLElement | null) : (el ?? null)
  }, [])
  /* read as it is when the page moves: a newer theatre learns its sections only once its file is there */
  const order = useRef(keys)
  order.current = keys
  const to = useCallback(
    (key: K, smooth: boolean, card?: string) => {
      const sc = scroller(),
        el = spot(key, card)
      if (!sc || !el) return
      const first = !card && key === (order.current[0] ?? key)
      const top = first ? 0 : sc.scrollTop + el.getBoundingClientRect().top - line(sc)
      sc.scrollTo({ top: Math.max(0, Math.round(top)), behavior: smooth && !calm() ? 'smooth' : 'auto' })
    },
    [scroller, spot, line],
  )
  const all = keys.join('|')
  useEffect(() => {
    const sc = scroller()
    if (!sc) return
    const spy = () => {
      if (held.current) return
      const y = line(sc) + 12
      let cur = keys[0]
      for (const k of keys) {
        const el = spot(k)
        if (el && el.getBoundingClientRect().top <= y) cur = k
      }
      if (sc.scrollTop > 0 && sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 4) cur = keys[keys.length - 1]
      setAt(cur)
    }
    const free = () => {
      held.current = null
    }
    const scrolls = (e: KeyboardEvent) => {
      if (['ArrowDown', 'ArrowUp', 'PageDown', 'PageUp', 'Home', 'End', ' '].includes(e.key)) free()
    }
    sc.addEventListener('scroll', spy, { passive: true })
    sc.addEventListener('wheel', free, { passive: true })
    sc.addEventListener('touchmove', free, { passive: true })
    sc.addEventListener('keydown', scrolls)
    return () => {
      sc.removeEventListener('scroll', spy)
      sc.removeEventListener('wheel', free)
      sc.removeEventListener('touchmove', free)
      sc.removeEventListener('keydown', scrolls)
    }
  }, [all, scroller, line, spot])
  /* the section a press asked for, until its address arrives: the page is already on its way there, and to its top */
  const pressed = useRef<K | null>(null)
  const press = useCallback(
    (key: K) => {
      mine.current = key
      if (key !== asked) pressed.current = key
      held.current = key
      setAt(key)
      to(key, true)
    },
    [asked, to],
  )
  /* Opened at a section, the page starts there, and stays there while the parts above it load, until the reader does something. Back
     finds the page scrolled as it was left (app/from.ts), so it is not moved then. */
  const first = useRef(true)
  useLayoutEffect(() => {
    const opening = first.current || !ready
    first.current = false
    const own = pressed.current === asked
    pressed.current = null
    if (own) return
    if (mine.current === asked && !anchor) return
    mine.current = asked
    if (opening && ((asked === keys[0] && !anchor) || Number(history.state?.top) > 0)) return
    const sc = scroller(),
      el = box.current
    if (!sc || !el) return
    held.current = asked
    setAt(asked)
    let frame = requestAnimationFrame(() => to(asked, !opening, anchor))
    const seen = new ResizeObserver(() => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => to(asked, false, anchor))
    })
    if (opening) for (const c of el.children) seen.observe(c)
    const stop = () => {
      cancelAnimationFrame(frame)
      seen.disconnect()
    }
    const events = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
    events.forEach(e => addEventListener(e, stop, { once: true, passive: true }))
    return () => {
      stop()
      events.forEach(e => removeEventListener(e, stop))
    }
  }, [asked, anchor])
  /* a full briefing opens and closes at the section the reader is in */
  const was = useRef(full)
  useLayoutEffect(() => {
    if (was.current === full) return
    was.current = full
    to(at, false)
  }, [full])
  return { box, row, at, press }
}

/* ---------------------------------------------------------------- a full briefing's columns */
/* Each column fills from the top, so no card leaves a hole beside a taller one. The grid has rows of ROW px (styles.css,
   [data-briefing]) and a card takes as many as it is tall, with the gap under it. */
const ROW = 4,
  UNDER = 12
function useRows(grid: RefObject<HTMLElement | null>, on: boolean) {
  useLayoutEffect(() => {
    const el = grid.current
    if (!el || !on) return
    const set = (card: Element) =>
      (card as HTMLElement).style.setProperty(
        '--rows',
        String(Math.ceil((card.getBoundingClientRect().height + UNDER) / ROW)),
      )
    const sizes = new ResizeObserver(seen => seen.forEach(e => set(e.target)))
    const had = new Set<Element>()
    const read = () => {
      for (const part of el.children)
        for (const card of part.matches('[data-sec]') ? part.children : [part])
          if (!had.has(card)) {
            had.add(card)
            set(card)
            sizes.observe(card)
          }
    }
    read()
    const more = new MutationObserver(read)
    for (const e of [el, ...el.querySelectorAll('[data-sec]')]) more.observe(e, { childList: true })
    return () => {
      sizes.disconnect()
      more.disconnect()
    }
  }, [on])
}

/* ---------------------------------------------------------------- the page */
export function PlacePage<K extends string>({
  data,
  name,
  eyebrow,
  sub,
  sections = [],
  section,
  onSection,
  anchor,
  back,
  trail,
  aside,
  go,
  state = 'ready',
  error,
  retry,
  headRef,
  phone = false,
  children,
}: {
  /* what kind of page it is, for the checks: theatre, country, site */
  data: string
  name: string
  /* what it is and where: "Theatre, Middle East" */
  eyebrow: string
  /* under the name: what is happening now */
  sub?: ReactNode
  /* its sections in order; one with nothing in it is left out */
  sections?: SectionRow<K>
  /* the section the address asks for */
  section: K
  onSection: (k: K) => void
  /* one card to open at instead of the section's first */
  anchor?: string
  /* one level up, where Back leads when the page was opened by a link */
  back: Route
  /* the page between World and this one, by name, where this one opened over it */
  trail?: [string, Route]
  aside?: ReactNode
  go: Go
  state?: 'loading' | 'failed' | 'ready'
  error?: unknown
  retry?: () => void
  headRef?: (el: HTMLHeadingElement | null) => void
  phone?: boolean
  children?: ReactNode
}) {
  const keys = sections.map(s => s[0])
  const full = useContext(PanelFull)?.on ?? false
  const asked = keys.includes(section) ? section : (keys[0] ?? section)
  const s = useSections(keys, asked, anchor, phone, state === 'ready', full)
  const present = useIsPresent()
  const cards = useRef<HTMLDivElement>(null)
  useRows(cards, full && state === 'ready')
  const title = useRef<HTMLHeadingElement | null>(null)
  /* the name joins the way back once its heading has scrolled out of sight, so it never shows twice */
  const [gone, setGone] = useState(false)
  useEffect(() => {
    const el = title.current,
      root = phone ? s.box.current?.closest('[data-phone-scroll]') : s.box.current
    if (!el || !root) return
    /* on a phone the head lies over the top of what scrolls */
    const seen = new IntersectionObserver(
      ([e]) => setGone(!e.isIntersecting && e.boundingClientRect.top < e.rootBounds!.top),
      { root, rootMargin: phone ? `-${PAGE_BAR_PHONE}px 0px 0px` : undefined },
    )
    seen.observe(el)
    return () => seen.disconnect()
  }, [phone, state])
  const pick = (k: K, byKey: boolean) => {
    if (state === 'ready') s.press(k)
    onSection(k)
    if (byKey) s.box.current?.querySelector<HTMLElement>(`[data-sec="${k}"]`)?.focus({ preventScroll: true })
  }
  const head = (
    <PageHead
      back={back}
      trail={trail}
      name={gone ? name : null}
      aside={state === 'ready' ? aside : undefined}
      go={go}
      phone={phone}
    />
  )
  if (state === 'failed')
    return (
      <div className={phone ? '' : 'flex h-full min-h-0 flex-col'} data-place={data} data-state="failed">
        {head}
        <Failed what={name} error={error} retry={retry} back={['Back to World', () => go({ v: 'brief' })]} />
      </div>
    )
  const body = (
    <>
      <header
        data-peek
        className={
          full
            ? 'relative flex min-h-[var(--hero)] flex-col justify-end px-6 pb-6 pt-4 [background:linear-gradient(0deg,var(--bg),transparent_40%),var(--fade)] max-[899px]:[background:linear-gradient(0deg,var(--bg)_12%,transparent_72%)] max-[899px]:px-4 max-[899px]:pb-4'
            : 'px-5 pb-2 pt-3 max-[899px]:px-4'
        }
      >
        <p className="eyebrow">{eyebrow}</p>
        <h1
          ref={el => {
            title.current = el
            headRef?.(el)
          }}
          tabIndex={-1}
          className={`mt-1 leading-tight tracking-tight outline-none [text-wrap:balance] ${full ? 'max-w-[14em] font-serif text-2xl' : 'font-serif text-xl'}`}
        >
          {name}
        </h1>
        {sub && <div className={`mt-1 leading-snug text-fg2 ${full ? 'text-sm' : 'text-xs'}`}>{sub}</div>}
        {full && <MapCredits className="absolute bottom-3 right-4" />}
      </header>
      {sections.length > 3 && (
        <nav
          ref={s.row}
          aria-label={`Parts of ${name}`}
          data-tour="tabs"
          data-sections
          className={`sticky z-sticky flex border-line bg-s1 px-3 ${phone ? 'top-[var(--ph,56px)] h-11 px-1' : 'top-0 h-10 items-center'} ${full && !phone ? 'mx-3 gap-1 rounded-r3 border' : 'justify-between border-b'}`}
        >
          <Glide
            on={s.at}
            n={sections.length}
            pill={!phone}
            inset={phone ? 'text' : 0}
            className={phone ? 'bottom-1.5 h-[2px] bg-sel' : 'inset-y-0 my-auto h-7 bg-pick'}
          />
          {sections.map(([k, label]) => (
            <button
              key={k}
              type="button"
              data-section={k}
              aria-current={s.at === k ? 'true' : undefined}
              onClick={e => pick(k, e.detail === 0)}
              className={`relative whitespace-nowrap rounded-r2 px-2 text-xs leading-none transition-colors duration-hover ${phone ? 'h-11 max-[389px]:px-1' : 'h-7 @max-[350px]:px-1'} ${s.at === k ? (phone ? 'text-fg' : 'chosen font-medium') : 'text-fg2 hover:text-fg'}`}
            >
              {label}
            </button>
          ))}
        </nav>
      )}
      <div
        ref={cards}
        data-cards
        data-briefing={full || undefined}
        className={`grid grid-cols-[minmax(0,1fr)] gap-3 pb-8 pt-3 max-[899px]:px-3 ${full ? 'min-h-full bg-bg px-3' : 'px-5'}`}
      >
        {state === 'loading' ? <Loading /> : children}
      </div>
    </>
  )
  if (phone)
    return (
      <div ref={s.box} className="@container" data-place={data} data-state={state}>
        {head}
        {body}
      </div>
    )
  return (
    <div
      className="relative flex h-full min-h-0 flex-col"
      style={full ? { ['--fade' as string]: FADE } : undefined}
      data-place={data}
      data-state={state}
    >
      {full && <i aria-hidden className="absolute inset-x-0 top-0 h-[58px] [background:var(--fade)]" />}
      {head}
      <div
        ref={s.box}
        /* the page that is on its way out must not be the one whose scroll is kept */
        data-keep-scroll={present || undefined}
        className="@container scroll-thin relative min-h-0 flex-1 overflow-y-auto"
      >
        {body}
      </div>
    </div>
  )
}

/* the globe behind a full briefing gives way to its title from the left */
const FADE =
  'linear-gradient(90deg, var(--bg) 6%, color-mix(in oklab, var(--bg) 62%, transparent) 34%, transparent 58%)'

/* the bar over a page in the panel: 46 px that never scroll away. Today has no way back, only its date. */
export function PageHead({
  back,
  trail,
  name,
  aside,
  go,
  phone = false,
  children,
}: {
  back?: Route
  trail?: [string, Route]
  name?: string | null
  aside?: ReactNode
  go: Go
  phone?: boolean
  children?: ReactNode
}) {
  const full = useContext(PanelFull)?.on
  const step = useContext(PanelStep),
    from = cameFrom()
  const say = from ? `Back to ${from}` : 'Back'
  return (
    <div
      data-page-head
      className={`flex shrink-0 items-center border-line px-2 ${phone ? 'sticky top-0 z-sticky h-12 gap-3 border-b bg-s1' : `h-[46px] gap-0.5 ${full ? 'z-sticky mx-3 mt-3 rounded-r3 border bg-s1' : 'border-b'}`}`}
    >
      {back && (
        <button type="button" onClick={() => goBack(() => go(back))} aria-label={say} title={say} className={BTN.icon}>
          <ArrowLeft size={16} aria-hidden />
        </button>
      )}
      {children ?? (
        <nav aria-label="Breadcrumb" className="min-w-0 flex-1 truncate px-1 text-xs text-fg3">
          <Lnk to={{ v: 'brief' }} go={go} className="tap text-fg2 hover:text-fg">
            World
          </Lnk>
          {trail && (
            <>
              {' / '}
              <Lnk to={trail[1]} go={go} className="tap text-fg2 hover:text-fg">
                {trail[0]}
              </Lnk>
            </>
          )}
          {name && (
            <span className="ww-fade">
              {' / '}
              <span className="text-fg">{name}</span>
            </span>
          )}
        </nav>
      )}
      {back && step && <StepButtons step={step} />}
      {aside}
      {/* from 900 px the one Copy link is in the bar at the top */}
      {phone && <CopyLink icon />}
      <FullButton />
      <HideButton />
    </div>
  )
}

/* one section: its cards, and what the row over them scrolls to */
export function PageSection({ k, label, children }: { k: string; label: string; children: ReactNode }) {
  return (
    <div
      data-sec={k}
      role="group"
      aria-label={label}
      tabIndex={-1}
      className="grid grid-cols-[minmax(0,1fr)] gap-3 outline-none empty:hidden"
    >
      {children}
    </div>
  )
}

/* ---------------------------------------------------------------- a card */
/* Its title on the left and one figure on the right that never wraps. tint: the colour of a state, which lies thinly over the card. */
export function Card({
  id,
  title,
  figure,
  tint,
  children,
  className = '',
}: {
  id?: string
  title?: ReactNode
  figure?: ReactNode
  tint?: string
  children: ReactNode
  className?: string
}) {
  return (
    <section
      data-card={id}
      style={tint ? ({ '--tint': tint } as CSSProperties) : undefined}
      className={`min-w-0 rounded-r3 border px-4 pb-3 pt-3 ${tint ? 'border-[color-mix(in_oklab,var(--tint)_22%,var(--line))] bg-[color-mix(in_oklab,var(--tint)_6%,var(--s1))]' : 'border-line bg-s2'} ${className}`}
    >
      {title && (
        <div className="mb-2 flex items-baseline justify-between gap-3">
          <h2 className="cardhead min-w-0 [text-wrap:balance]">{title}</h2>
          {figure != null && <span className="num shrink-0 whitespace-nowrap text-2xs text-fg3">{figure}</span>}
        </div>
      )}
      {children}
    </section>
  )
}

/* More of a card, behind a button that says what is inside and how many. What it holds is drawn when it is opened, so a file that only
   it needs is asked for only then. */
export function Fold({
  closed,
  open,
  start = false,
  name,
  children,
}: {
  closed: string
  /* what the button says once it is open */
  open: string
  start?: boolean
  /* for a check or a link that opens it */
  name?: string
  children: () => ReactNode
}) {
  const [on, setOn] = useState(start)
  useEffect(() => {
    if (start) setOn(true)
  }, [start])
  return (
    <>
      {on && <div className="ww-fade">{children()}</div>}
      <button
        type="button"
        data-fold={name}
        aria-expanded={on}
        onClick={() => setOn(!on)}
        className="tap mt-2 flex min-h-6 items-center text-left text-xs text-fg2 underline decoration-line2 underline-offset-4 transition-colors duration-hover hover:text-fg pointer-coarse:min-h-11"
      >
        {on ? open : closed}
      </button>
    </>
  )
}

/* true once the part is about to come into view, so that what only it needs is asked for only then */
export function useNear<T extends HTMLElement>(): [RefObject<T | null>, boolean] {
  const ref = useRef<T>(null),
    [near, setNear] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || near) return
    const seen = new IntersectionObserver(([e]) => e.isIntersecting && setNear(true), {
      root: el.closest('[data-keep-scroll], [data-phone-scroll]'),
      rootMargin: '400px',
    })
    seen.observe(el)
    return () => seen.disconnect()
  }, [near])
  return [ref, near]
}

/* a card's own note, under what it explains */
export const CardNote = ({ children, className = 'mt-2' }: { children: ReactNode; className?: string }) => (
  <p className={`text-2xs leading-normal text-fg3 ${className}`}>{children}</p>
)

/* still blocks in the shape of the cards, a moment after the page asks */
const Loading = () => (
  <div role="status" aria-busy="true" aria-label="Loading" className="grid gap-3">
    {['h-40', 'h-48', 'h-32', 'h-32'].map((h, i) => (
      <div key={i} className={`ww-hold rounded-r3 bg-[var(--line)] ${h}`} />
    ))}
  </div>
)

/* A page takes the focus on its heading when it opens, so a keyboard or screen reader user lands on the place */
export function useHeadFocus(key: string) {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (
      document.activeElement &&
      document.activeElement !== document.body &&
      !document.activeElement.closest('a,button')
    )
      return
    ref.current?.focus({ preventScroll: true })
  }, [key])
  return ref
}
