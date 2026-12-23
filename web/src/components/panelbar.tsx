/* World's panels, seen from outside: the surface they are drawn on, the button in a panel's own head that closes it, and the bar a closed
   one leaves in its corner, which still says something and opens it again. Which panels are open, and every size, is app/panels.ts. */
import { createContext, useContext, type ReactNode } from 'react'
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
} from 'lucide-react'
import { BAR, BAR_LIST, type Side } from '../app/panels'
import type { OneLine } from '../app/oneline'

export const LOOK = 'border border-line2 bg-[color-mix(in_oklab,var(--s1)_92%,transparent)] backdrop-blur-[12px]'
const WORDS: Record<Side, { hide: string; show: string; key: string }> = {
  list: { hide: 'Hide the list', show: 'Show the list', key: '[' },
  detail: { hide: 'Hide details', show: 'Show details', key: ']' },
}
const icon =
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
      className={`${icon} ${className}`}
    >
      <I size={16} strokeWidth={1.6} aria-hidden />
    </button>
  )
}

/* a side panel over the globe. Closed, it has slid out past the edge it stands at and cannot be reached; its width never eases. */
export function SidePanel({
  side,
  open,
  width,
  hide,
  children,
}: {
  side: Side
  open: boolean
  width: number
  hide: () => void
  children: ReactNode
}) {
  return (
    <div
      data-panel={side}
      inert={!open}
      style={{ width }}
      className={`absolute bottom-3 top-3 z-sticky flex min-h-0 flex-col overflow-hidden rounded-r3 @container transition-[transform,visibility] duration-arrive ease-out ${LOOK} ${side === 'list' ? 'left-3' : 'right-3'} ${open ? '' : `invisible ${side === 'list' ? '-translate-x-[calc(100%+24px)]' : 'translate-x-[calc(100%+24px)]'}`}`}
    >
      <PanelHide.Provider value={{ side, hide }}>{children}</PanelHide.Provider>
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

/* back: the way back, where a place is open. step: the theatre before and after it in the list's order; null at either end. */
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
  step?: { prev: (() => void) | null; next: (() => void) | null }
}) {
  const { show: say, key } = WORDS.detail,
    slim = width < 300
  return (
    <div data-bar="detail" className={`${bar} right-3`} style={{ width, height: BAR }}>
      {back && (
        <button type="button" onClick={back} aria-label="Back" title="Back" className={`${icon} ${slim ? '!w-6' : ''}`}>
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
      {step && !slim && (
        <>
          <button
            type="button"
            onClick={step.prev ?? undefined}
            disabled={!step.prev}
            aria-label="Previous theatre"
            title="Previous theatre"
            className={`${icon} !w-6`}
          >
            <ChevronLeft size={15} aria-hidden />
          </button>
          <button
            type="button"
            onClick={step.next ?? undefined}
            disabled={!step.next}
            aria-label="Next theatre"
            title="Next theatre"
            className={`${icon} !w-6`}
          >
            <ChevronRight size={15} aria-hidden />
          </button>
        </>
      )}
      {/* the same press as the name beside it, so a keyboard and a screen reader meet it once */}
      <button type="button" onClick={show} tabIndex={-1} aria-hidden className={`${icon} ${slim ? '!w-6' : ''}`}>
        <PanelRightOpen size={16} strokeWidth={1.6} />
      </button>
    </div>
  )
}
