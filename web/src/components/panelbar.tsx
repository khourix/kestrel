/* World's panels, seen from outside: the surface they are drawn on, the button in a panel's own head that closes it, and the bar a closed
   one leaves in its corner, which still says something and opens it again. Which panels are open, and every size, is app/panels.ts. */
import { createContext, useContext, useEffect, useRef, type ReactNode } from 'react'
import {
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Maximize2,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
} from 'lucide-react'
import { BAR, BAR_LIST, type Side } from '../app/panels'
import type { OneLine } from '../app/oneline'

export const LOOK = 'border border-line2 bg-[color-mix(in_oklab,var(--s1)_95%,transparent)]'
const WORDS: Record<Side, { hide: string; show: string; key: string }> = {
  list: { hide: 'Hide the list', show: 'Show the list', key: '[' },
  detail: { hide: 'Hide details', show: 'Show details', key: ']' },
}
export const ICON =
  'tap grid h-8 w-8 shrink-0 place-items-center rounded-r2 text-fg2 transition-colors duration-hover hover:bg-s2 hover:text-fg disabled:opacity-40'

/* how a panel's head closes it; null on a phone and on a page, where there is nothing to close */
type Hide = { side: Side; hide: () => void }
export const PanelHide = createContext<Hide | null>(null)
export function HideButton({ className = '' }: { className?: string }) {
  const p = useContext(PanelHide)
  if (!p) return null
  const { hide, key } = WORDS[p.side],
    I = p.side === 'list' ? PanelLeftClose : PanelRightClose
  return (
    <button
      type="button"
      data-hide={p.side}
      onClick={p.hide}
      aria-label={hide}
      aria-expanded
      aria-keyshortcuts={key}
      title={`${hide} (${key})`}
      className={`${ICON} ${className}`}
    >
      <I size={16} strokeWidth={1.6} aria-hidden />
    </button>
  )
}

/* A full briefing: a place's page over the whole of World, with the globe as its head. null where the open page has no such form. */
export const PanelFull = createContext<{ on: boolean; toggle: () => void } | null>(null)
export function FullButton() {
  const full = useContext(PanelFull)
  if (!full) return null
  const say = full.on ? 'Close the full briefing' : 'Open the full briefing',
    I = full.on ? Minimize2 : Maximize2
  return (
    <button type="button" data-full={full.on} onClick={full.toggle} aria-label={say} title={say} className={ICON}>
      <I size={15} strokeWidth={1.6} aria-hidden />
    </button>
  )
}

/* the page before and after the open one, in the order of the list the reader came from; null at either end. A page that has neither has
   no such buttons. */
export type Step = { what: string; prev: (() => void) | null; next: (() => void) | null }
export const PanelStep = createContext<Step | null>(null)
export function StepButtons({ step, slim = false }: { step: Step; slim?: boolean }) {
  const one = (way: 'Previous' | 'Next', to: (() => void) | null) => (
    <button
      type="button"
      onClick={to ?? undefined}
      disabled={!to}
      aria-label={`${way} ${step.what}`}
      title={`${way} ${step.what}`}
      className={`${ICON} ${slim ? '!w-6' : ''}`}
    >
      {way === 'Previous' ? <ChevronUp size={16} aria-hidden /> : <ChevronDown size={16} aria-hidden />}
    </button>
  )
  return (
    <>
      {one('Previous', step.prev)}
      {one('Next', step.next)}
    </>
  )
}

/* ↑ and ↓ do what the two buttons do. Inside the open page the arrows scroll it; its title is not inside, for the focus lands there by
   itself as the page opens (place/page.tsx) and the arrows go on through the list. */
const NOT_THERE =
  'input,textarea,select,[contenteditable],[role=slider],[role=tablist],[role=grid],[role=listbox],[role=tab],[cmdk-root],[data-panel="detail"]:not(:has(h1:focus))'
export function useStepKeys(step: Step | null, on: boolean) {
  const now = useRef(step)
  now.current = step
  useEffect(() => {
    if (!on) return
    const k = (e: KeyboardEvent) => {
      const s = now.current
      if (
        !s ||
        (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') ||
        e.defaultPrevented ||
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        (e.target as HTMLElement)?.closest?.(NOT_THERE) ||
        document.querySelector('[aria-modal="true"]')
      )
        return
      e.preventDefault()
      ;(e.key === 'ArrowUp' ? s.prev : s.next)?.()
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [on])
}

/* a side panel over the globe. Closed, it has slid out past the edge it stands at and cannot be reached; its width never eases. */
export function SidePanel({
  side,
  open,
  width,
  hide,
  full = false,
  children,
}: {
  side: Side
  open: boolean
  width: number
  hide: () => void
  /* a full briefing: the panel takes all of World and has no surface of its own, so that the globe shows behind its head */
  full?: boolean
  children: ReactNode
}) {
  return (
    <div
      data-panel={side}
      inert={!open}
      style={full ? undefined : { width }}
      className={
        full
          ? 'absolute inset-0 z-sticky flex min-h-0 flex-col overflow-hidden @container'
          : `absolute bottom-3 top-3 z-sticky flex min-h-0 flex-col overflow-hidden rounded-r3 @container transition-[translate,visibility] ${LOOK} ${side === 'list' ? 'left-3' : 'right-3'} ${open ? 'duration-arrive ease-land' : `invisible duration-leave ease-exit ${side === 'list' ? '-translate-x-[calc(100%+24px)]' : 'translate-x-[calc(100%+24px)]'}`}`
      }
    >
      <PanelHide.Provider value={full ? null : { side, hide }}>{children}</PanelHide.Provider>
    </div>
  )
}

/* a bar's two lines. say: what a press does, which a screen reader hears first */
const Words = ({ say, name, line, slim = false }: OneLine & { say: string; slim?: boolean }) => (
  <span className="min-w-0 flex-1 text-left">
    <span className="sr-only">{say}. </span>
    <b
      data-bar-name
      className={`block truncate font-medium leading-tight tracking-tight ${slim ? 'text-xs' : 'text-sm'}`}
    >
      {name}
    </b>
    <span className="num block truncate text-2xs leading-tight text-fg2">{line}</span>
  </span>
)
const bar = `absolute top-3 z-sticky flex items-center gap-0.5 rounded-r3 px-1 ww-fade ${LOOK}`
const main =
  'flex h-10 min-w-0 flex-1 items-center gap-2 rounded-r2 px-1 text-fg transition-colors duration-hover hover:bg-s2'

export function ListBar({ line, show }: { line: string; show: () => void }) {
  const { show: say, key } = WORDS.list
  return (
    <div data-bar="list" className={`${bar} left-3`} style={{ width: BAR_LIST, height: BAR }}>
      <button
        type="button"
        data-show="list"
        onClick={show}
        aria-expanded={false}
        aria-keyshortcuts={key}
        title={`${say} (${key})`}
        className={main}
      >
        <PanelLeftOpen size={16} strokeWidth={1.6} className="ml-1 shrink-0 text-fg2" aria-hidden />
        <Words say={say} name="Theatres" line={line} />
      </button>
    </div>
  )
}

/* back: the way back, where a place is open */
export function DetailBar({
  at,
  width,
  show,
  back,
  step,
}: {
  at: OneLine
  width: number
  show: () => void
  back?: () => void
  step?: Step
}) {
  const { show: say, key } = WORDS.detail,
    slim = width < 300
  return (
    <div data-bar="detail" className={`${bar} right-3`} style={{ width, height: BAR }}>
      {back && (
        <button type="button" onClick={back} aria-label="Back" title="Back" className={`${ICON} ${slim ? '!w-6' : ''}`}>
          <ArrowLeft size={15} aria-hidden />
        </button>
      )}
      <button
        type="button"
        data-show="detail"
        onClick={show}
        aria-expanded={false}
        aria-keyshortcuts={key}
        title={`${say} (${key})`}
        className={main}
      >
        <Words say={say} {...at} slim={slim} />
      </button>
      {step && !slim && <StepButtons step={step} slim />}
      {/* the same press as the name beside it, so a keyboard and a screen reader meet it once */}
      <button type="button" onClick={show} tabIndex={-1} aria-hidden className={`${ICON} ${slim ? '!w-6' : ''}`}>
        <PanelRightOpen size={16} strokeWidth={1.6} />
      </button>
    </div>
  )
}
