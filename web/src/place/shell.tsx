/* The one frame of every place (KESTREL_SPEC.md 7.2 and 7.5): crumbs, the head with its three facts, the tabs, and a body that scrolls
   in its own pane. The lead sentence opens the Overview and is on no other tab, so the head is the same height on all of them and
   the tabs never move. Each tab ends with a door to the next. */
import { useEffect, useLayoutEffect, useRef, type ReactNode } from 'react'
import { Door, DoorButton, Failed, LevelChip, NowMark, Shape, Tabs, tabPanel } from '../components/ui'
import { pinTop } from '../components/pane'
import { Crumbs } from '../pages/views'
import type { Level, NowTier, PlaceKind, Route } from '../data/data'

type Go = (r: Route) => void
const KIND_WORD: Record<PlaceKind, string> = { country: 'Country', theatre: 'Theatre', lane: 'Sea lane', site: 'Site' }

/* ---------------------------------------------------------------- PlaceHead */
/* The kind in mono above the name, then the place's three facts (facts.tsx). How unusual its signals read is on its Signals tab, not
   here: beside a danger of Critical, "near their usual" read as a contradiction. While its file is on the way (loading), still bars
   stand in for what is not known yet. */
export type HeadState = 'loading' | 'shown' | 'switched-off' | 'not-enough' | 'provisional' | 'emerging' | 'none'
const STATE_WORD: Partial<Record<HeadState, string>> = { emerging: 'Emerging', provisional: 'Provisional' }
const Hold = ({ w }: { w: string }) => (
  <span aria-hidden className={`ww-hold inline-block h-[0.8em] rounded-r1 bg-[var(--line)] align-baseline ${w}`} />
)
export function PlaceHead({
  kind,
  kindWord,
  where,
  name,
  members,
  state,
  level,
  now,
  facts,
  phone = false,
  headRef,
}: {
  kind: PlaceKind
  /* in place of the kind's own word: "Theatre and country" */
  kindWord?: string
  where?: string
  name: string
  members?: ReactNode
  state: HeadState
  level?: Level | null
  now?: NowTier | null
  /* Now, Next four weeks, Standing danger (facts.tsx); a head without them keeps the mark and the level beside the name */
  facts?: ReactNode
  phone?: boolean
  headRef?: React.Ref<HTMLHeadingElement>
}) {
  return (
    <div data-head={state}>
      <p className="font-mono text-2xs uppercase tracking-wide text-fg3">
        {kindWord ?? KIND_WORD[kind]}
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
        {!facts && now && <NowMark now={now} className="text-xs" />}
        {!facts && level && <LevelChip level={level} />}
      </div>
      {facts}
      {(state === 'loading' || STATE_WORD[state] || members) && (
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
          {state === 'loading' ? (
            <span className="text-2xs">
              <Hold w="w-[22ch]" />
            </span>
          ) : (
            STATE_WORD[state] && <span className="text-2xs text-fg3">{STATE_WORD[state]}</span>
          )}
          {members}
        </div>
      )}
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
  tabs: readonly (readonly [K, string, number?])[] | null
  tab: K
  onTab: (k: K) => void
  phone?: boolean
}) {
  /* one tab is no choice: the page is the tab */
  if (tabs && tabs.length < 2) return null
  return (
    <div
      className={
        phone
          ? 'sticky top-[var(--ph,56px)] z-sticky border-b border-line bg-s1 [&_[role=tab]]:px-2 [&_[role=tablist]]:justify-between [&_[role=tablist]]:px-2'
          : 'shrink-0 @max-[460px]:[&_[role=tab]]:px-2 @max-[460px]:[&_[role=tablist]]:justify-between @max-[460px]:[&_[role=tablist]]:px-3'
      }
      data-tour="tabs"
    >
      {tabs ? (
        <Tabs id={id} label={`${name} dossier`} value={tab} onChange={onTab} panel tabs={tabs} />
      ) : (
        /* which tabs it has is not known until its file is here */
        <div className="flex h-10 items-center gap-6 px-5 max-[899px]:px-4" aria-hidden>
          {[8, 6, 6].map((w, i) => (
            <i key={i} className="ww-hold h-3.5 rounded-r1 bg-[var(--line)]" style={{ width: `${w}ch` }} />
          ))}
        </div>
      )}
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
  end,
  children,
}: {
  aside?: ReactNode
  /* the way on from the last tab */
  end?: { to: Route; label: string; sub?: string }
  kind: PlaceKind
  tid: string
  crumbs: [string, Route?][]
  back: Route
  go: Go
  head: ReactNode
  lead?: ReactNode
  name: string
  /* null while it is not known yet which tabs the place has */
  tabs: readonly (readonly [K, string, number?])[] | null
  tab: K
  onTab: (k: K) => void
  state?: 'loading' | 'failed' | 'notfound' | 'ready'
  error?: unknown
  retry?: () => void
  phone?: boolean
  children?: ReactNode
}) {
  /* a tab picked further down starts at its own top: the pane's, or on a phone the line under the pinned tabs */
  const pane = useRef<HTMLDivElement>(null),
    was = useRef(tab)
  useLayoutEffect(() => {
    if (was.current === tab) return
    was.current = tab
    const el = pane.current
    if (!el) return
    if (!phone) {
      el.scrollTop = 0
      return
    }
    const sc = el.closest<HTMLElement>('[data-phone-scroll]'),
      head = el.querySelector('header')
    if (!sc || !head) return
    const y = head.getBoundingClientRect().bottom - sc.getBoundingClientRect().top + sc.scrollTop - pinTop(sc)
    if (sc.scrollTop > y) sc.scrollTop = y
  }, [tab, phone])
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
  /* loading keeps the final layout's shape: the head's name, the tabs, the lead's lines held, then the body's tiles */
  const first = tabs?.[0]?.[0] ?? tab
  const leadBox =
    tab !== first ? null : state === 'loading' ? (
      <div className="flex h-15 flex-col justify-center gap-2 px-5 max-[899px]:px-4" aria-hidden>
        <div className="ww-hold h-3.5 w-[92%] rounded-r1 bg-[var(--line)]" />
        <div className="ww-hold h-3.5 w-[58%] rounded-r1 bg-[var(--line)]" />
      </div>
    ) : lead ? (
      <div
        data-lead
        className={`px-5 pt-3 font-serif leading-snug text-fg [text-wrap:pretty] max-[899px]:px-4 ${phone ? 'text-sm' : 'text-md'}`}
      >
        {lead}
      </div>
    ) : null
  const next = tabs?.[tabs.findIndex(x => x[0] === tab) + 1]
  const body =
    state === 'loading' ? (
      <>
        {leadBox}
        <Shape kind="tiles" n={4} />
      </>
    ) : (
      <div {...(tabs && tabs.length > 1 ? tabPanel(tid, tab) : {})} className="outline-none" data-tab={tab}>
        {leadBox}
        {children}
        <div className="px-5 pb-5 max-[899px]:px-4">
          {next ? (
            <DoorButton onClick={() => onTab(next[0])} label={`${name}: ${next[1]}`} />
          ) : (
            end && <Door to={end.to} go={go} label={end.label} sub={end.sub} />
          )}
        </div>
      </div>
    )
  if (phone)
    return (
      <div ref={pane} className="@container relative pb-4" data-place={kind} data-state={state}>
        {crumbBar}
        <header className="px-4 pb-2 pt-1">{head}</header>
        <PlaceTabs id={tid} name={name} tabs={tabs} tab={tab} onTab={onTab} phone />
        {body}
      </div>
    )
  return (
    <div className="flex h-full min-h-0 flex-col" data-place={kind} data-state={state}>
      {crumbBar}
      <header className="shrink-0 px-5 pb-2 pt-1">{head}</header>
      <PlaceTabs id={tid} name={name} tabs={tabs} tab={tab} onTab={onTab} />
      <div ref={pane} className="@container scroll-thin relative min-h-0 flex-1 overflow-y-auto border-t border-line">
        {body}
      </div>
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
