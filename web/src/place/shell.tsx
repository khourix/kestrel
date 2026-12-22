/* The one frame of every place (KESTREL_SPEC.md 7.2 and 7.5): crumbs, the head, the lead sentence, the tabs, and a body that
   scrolls in its own pane. A country opens in it today; theatres, sites and sea lanes move into it in K7 and K8. */
import { useEffect, useRef, type ReactNode } from 'react'
import { Failed, LevelChip, NowMark, Shape, Tabs, tabPanel } from '../components/ui'
import { Crumbs } from '../pages/views'
import type { Level, Lines, NowTier, PlaceKind, Route } from '../data/data'
import { ReadingBar } from './parts'

type Go = (r: Route) => void
const KIND_WORD: Record<PlaceKind, string> = { country: 'Country', theatre: 'Theatre', lane: 'Sea lane', site: 'Site' }

/* ---------------------------------------------------------------- PlaceHead */
/* The kind in mono above the name, Now beside it, then the level and the reading once the place's gate has passed; until then the
   words "Reading not yet switched on" instead of a number (rule 4: a number whose lines show is a level in all but name). A place
   with no score says "Not enough to read", gate or no gate. While its file is on the way (loading), still bars stand in for what is
   not known yet: it never says a reading is off before it has looked. */
export type HeadState = 'loading' | 'shown' | 'switched-off' | 'not-enough' | 'provisional' | 'emerging' | 'none'
const Hold = ({ w }: { w: string }) => (
  <span aria-hidden className={`ww-hold inline-block h-[0.8em] rounded-r1 bg-[var(--line)] align-baseline ${w}`} />
)
export function PlaceHead({
  kind,
  where,
  name,
  members,
  state,
  level,
  warning = false,
  now,
  score,
  lines,
  trend,
  phone = false,
  headRef,
  note,
}: {
  kind: PlaceKind
  where?: string
  name: string
  members?: ReactNode
  state: HeadState
  level?: Level | null
  /* the level is a theatre's early warning */
  warning?: boolean
  now?: NowTier | null
  score?: number | null
  lines?: Lines | null
  trend?: (number | null)[]
  phone?: boolean
  headRef?: React.Ref<HTMLHeadingElement>
  /* one short line under the reading, such as where the level comes from */
  note?: ReactNode
}) {
  return (
    <div data-head={state}>
      <p className="font-mono text-2xs uppercase tracking-wide text-fg3">
        {KIND_WORD[kind]}
        {where ? ` · ${where}` : ''}
      </p>
      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
        <h1
          ref={headRef}
          tabIndex={-1}
          className={`font-semibold leading-tight tracking-tighter outline-none ${phone ? 'text-lg' : 'text-xl'}`}
        >
          {name || (
            <>
              <span className="sr-only">Loading</span>
              <Hold w="w-[9ch]" />
            </>
          )}
        </h1>
        {now && <NowMark now={now} className="text-xs" />}
        {/* a country whose level is its escalation chance has one even when too little is live to read */}
        {(state === 'shown' || (kind === 'country' && state === 'not-enough')) && level && (
          <LevelChip level={level} country={kind === 'country'} />
        )}
        {/* a theatre with no labelled history takes its countries' level (docs/ROLLUP.md) */}
        {state !== 'shown' && kind === 'theatre' && level && (
          <LevelChip level={level} country={!warning} warning={warning} />
        )}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        {state === 'none' ? null : state === 'loading' ? (
          <span className="text-2xs">
            <Hold w="w-[22ch]" />
          </span>
        ) : state === 'shown' ? (
          <ReadingBar score={score ?? null} lines={lines ?? null} trend={trend} label={name} />
        ) : (
          <span className="text-2xs text-fg3">
            {state === 'switched-off'
              ? 'Reading not yet switched on'
              : state === 'not-enough'
                ? 'Not enough to read'
                : state === 'emerging'
                  ? 'Emerging'
                  : 'Provisional'}
          </span>
        )}
        {members}
      </div>
      {note && <p className="mt-2 max-w-prose text-2xs text-fg2">{note}</p>}
    </div>
  )
}

/* ---------------------------------------------------------------- PlaceTabs */
export function PlaceTabs<K extends string>({
  id,
  name,
  tabs,
  tab,
  onTab,
  phone = false,
}: {
  id: string
  name: string
  tabs: readonly (readonly [K, string, number?])[]
  tab: K
  onTab: (k: K) => void
  phone?: boolean
}) {
  return (
    <div
      className={
        phone
          ? 'sticky top-[var(--ph,56px)] z-sticky border-b border-line bg-s1 [&_[role=tab]]:px-2 [&_[role=tablist]]:justify-between [&_[role=tablist]]:px-2'
          : 'shrink-0'
      }
    >
      <Tabs id={id} label={`${name} dossier`} value={tab} onChange={onTab} panel tabs={tabs} />
    </div>
  )
}

/* ---------------------------------------------------------------- PlaceShell */
export function PlaceShell<K extends string>({
  kind,
  tid,
  crumbs,
  back,
  go,
  head,
  lead,
  name,
  tabs,
  tab,
  onTab,
  state = 'ready',
  error,
  retry,
  phone = false,
  aside,
  children,
}: {
  aside?: ReactNode
  kind: PlaceKind
  tid: string
  crumbs: [string, Route?][]
  back: Route
  go: Go
  head: ReactNode
  lead?: ReactNode
  name: string
  tabs: readonly (readonly [K, string, number?])[]
  tab: K
  onTab: (k: K) => void
  state?: 'loading' | 'failed' | 'notfound' | 'ready'
  error?: unknown
  retry?: () => void
  phone?: boolean
  children?: ReactNode
}) {
  const crumbBar = <Crumbs back={back} items={crumbs} go={go} aside={state === 'ready' ? aside : undefined} />
  if (state === 'notfound')
    return (
      <div className="flex h-full min-h-0 flex-col" data-place={kind} data-state="notfound">
        {crumbBar}
        <div className="px-5 pt-2 max-[899px]:px-4">
          <p className="font-mono text-2xs uppercase tracking-wide text-fg3">{KIND_WORD[kind]}</p>
          <h1 className="mt-1 text-xl font-semibold tracking-tighter">No {KIND_WORD[kind].toLowerCase()} here</h1>
          <p className="mt-2 text-sm text-fg2">
            {kind === 'country'
              ? 'Country addresses use the three-letter ISO code in lower case, such as /country/irq/.'
              : 'Check the address, or find the place with search.'}
          </p>
        </div>
      </div>
    )
  if (state === 'failed')
    return (
      <div className="flex h-full min-h-0 flex-col" data-place={kind} data-state="failed">
        {crumbBar}
        <Failed what={name} error={error} retry={retry} back={['Back to World', () => go({ v: 'brief' })]} />
      </div>
    )
  /* loading keeps the final layout's shape: the head's name, the lead's lines held, the tabs, then the body's tiles */
  const leadBox =
    state === 'loading' ? (
      <div className="mt-2 flex h-11 flex-col justify-center gap-2" aria-hidden>
        <div className="ww-hold h-3.5 w-[92%] rounded-r1 bg-[var(--line)]" />
        <div className="ww-hold h-3.5 w-[58%] rounded-r1 bg-[var(--line)]" />
      </div>
    ) : lead ? (
      <p className="mt-2 font-serif text-md leading-snug text-fg [text-wrap:pretty]">{lead}</p>
    ) : null
  const body =
    state === 'loading' ? (
      <Shape kind="tiles" n={4} />
    ) : (
      <div {...tabPanel(tid, tab)} className="outline-none" data-tab={tab}>
        {children}
      </div>
    )
  if (phone)
    return (
      <div className="pb-4" data-place={kind} data-state={state}>
        {crumbBar}
        <header className="px-4 pb-2 pt-1">
          {head}
          {leadBox}
        </header>
        <PlaceTabs id={tid} name={name} tabs={tabs} tab={tab} onTab={onTab} phone />
        {body}
      </div>
    )
  return (
    <div className="flex h-full min-h-0 flex-col" data-place={kind} data-state={state}>
      {crumbBar}
      <header className="shrink-0 px-5 pb-3 pt-1">
        {head}
        {leadBox}
      </header>
      <PlaceTabs id={tid} name={name} tabs={tabs} tab={tab} onTab={onTab} />
      <div className="@container scroll-thin relative min-h-0 flex-1 overflow-y-auto border-t border-line">{body}</div>
    </div>
  )
}

/* A dossier takes focus on its heading when it opens (section 13), so a keyboard or screen reader user lands on the place */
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
