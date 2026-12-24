import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { m, AnimatePresence } from 'motion/react'
import { Command } from 'cmdk'
import {
  Globe,
  Activity,
  ClipboardCheck,
  Sun,
  SlidersHorizontal,
  Search,
  Satellite,
  BookOpen,
  Link2,
  History,
  CornerDownLeft,
  Monitor,
  MapPin,
  Newspaper,
  RefreshCw,
  Flag,
  Waves,
} from 'lucide-react'
import {
  useSignals,
  useCountries,
  usePlaces,
  fold,
  short,
  baseState,
  fmtZ,
  type Brief,
  type LiveMap,
  type PlaceRow,
  type Route,
  type PlacesQuery,
  levelSay,
  byLevel,
  boardTheatres,
} from '../data/data'
import { OTHER_NAMES, SIGNAL_WORDS } from '../data/othernames'
import { TERMS, ORDER as TERM_ORDER, type TermKey } from '../data/glossary'
import { useDialogFocus } from './settings'
import { Skeleton } from '../components/ui'
import { focusOnMap } from '../map/sat'
import { gradeAll, GRADE_WORD } from '../data/grade'
import { EASE, T } from './motion'
import { NAME } from '../data/brand'
import { theatreOf } from './pairs'

/* The command menu (⌘K, Ctrl+K or /): pages and actions first, then what was picked lately, theatres, bases, signals and glossary
   terms. Once typing, every place in places.json comes first (KESTREL_SPEC.md 8.12): countries, theatres, sea lanes, then sites,
   at most PLACE_MAX of each, matched on the name and other names with case and accents ignored ("cote" finds Côte d'Ivoire,
   "UK" the United Kingdom, "Houthis" Yemen: data/othernames.ts). Typing ranks a name that is exactly the words first, then one
   that starts with them, then a word inside it. A filtered list is found by its words too ("critical countries").
   Arrow keys move, Enter opens, Escape closes.
   Recent picks are kept in this browser ("ww-recent"); with storage blocked the list simply stays empty. */

type Pick = { k: 'theatre' | 'base' | 'signal' | 'term' | 'country'; id: string; label: string }
const RECENT = 'ww-recent'
const loadRecent = (): Pick[] => {
  try {
    const x = JSON.parse(localStorage.getItem(RECENT) || '[]')
    return Array.isArray(x)
      ? x.filter(p => p && typeof p.id === 'string' && typeof p.label === 'string').slice(0, 5)
      : []
  } catch {
    return []
  }
}
const saveRecent = (p: Pick) => {
  try {
    localStorage.setItem(
      RECENT,
      JSON.stringify([p, ...loadRecent().filter(x => !(x.k === p.k && x.id === p.id))].slice(0, 5)),
    )
  } catch {
    /* private mode: nothing kept */
  }
}
/* Ground: a diamond within a diamond (the rail's mark) */
const GroundIcon = ({ size = 15 }: { size?: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinejoin="round"
    aria-hidden
  >
    <path d="M12 3l9 9-9 9-9-9z" />
    <path d="M12 9l3 3-3 3-3-3z" />
  </svg>
)
const CHANGED = ['out', 'in', 'changed']
const SIG_MAX = 40
const BASE_MAX = 12
const PLACE_MAX = 8
/* Matching is done here, not by cmdk (its filter scores every item on every key): each searchable thing has its words lowercased
   once, and a query ranks it 5 when one of its names is the query ("uk" is the United Kingdom before it is the start of Ukraine), 4
   when the name starts with the query, 3 when a word in it does, 2 when the query is inside it, and 1 when every word of the query
   is somewhere in it ("crisiswatch south china" finds "CrisisWatch rating, South China Sea region"). */
const rank = (hay: string, q: string, words: string[]) =>
  hay.startsWith(q)
    ? 4
    : hay.includes(' ' + q) || hay.includes('_' + q)
      ? 3
      : hay.includes(q)
        ? 2
        : words.length > 1 && words.every(x => hay.includes(x))
          ? 1
          : 0
type Hit<T> = { r: number; x: T }
function search<T>(
  index: { hay: string; names?: string[]; x: T }[],
  q: string,
  max = Infinity,
  tie: (a: T, b: T) => number = () => 0,
): T[] {
  if (!q) return index.map(i => i.x)
  const words = q.split(/\s+/).filter(Boolean),
    out: Hit<T>[] = []
  for (const i of index) {
    const r = i.names?.includes(q) ? 5 : rank(i.hay, q, words)
    if (r) out.push({ r, x: i.x })
  }
  return out
    .sort((a, b) => b.r - a.r || tie(a.x, b.x))
    .slice(0, max)
    .map(h => h.x)
}

/* the backdrop dims without a blur: a blur over the whole window is redrawn on every key and made typing slow (A14) */
export default function CommandMenu({
  open,
  setOpen,
  go,
  toggleTheme,
  openSettings,
  copyLink,
  brief,
  live,
  early,
}: {
  early?: React.RefObject<string>
  open: boolean
  setOpen: (b: boolean) => void
  go: (r: Route) => void
  toggleTheme: () => void
  openSettings: () => void
  copyLink: () => void
  brief: Brief
  live?: LiveMap
}) {
  const sigs = useSignals(open)
  const [q, setQ] = useState('')
  const [recent, setRecent] = useState<Pick[]>(loadRecent)
  const box = useRef<HTMLDivElement>(null)
  useDialogFocus(open, box)
  /* the field takes the focus as the menu opens (autoFocus alone loses it to the motion mount), so typing and Enter go straight to it */
  useEffect(() => {
    if (!open) return
    let n = 0,
      id = 0
    const f = () => {
      const i = box.current?.querySelector<HTMLInputElement>('[cmdk-input]')
      if (i) i.focus()
      else if (n++ < 20) id = requestAnimationFrame(f)
    }
    id = requestAnimationFrame(f)
    return () => cancelAnimationFrame(id)
  }, [open])
  /* the field is emptied when the menu closes, not when it opens, so keys typed at once after ⌘K are kept */
  useEffect(() => {
    if (open) {
      setRecent(loadRecent())
      if (early?.current) {
        const k = early.current
        early.current = ''
        setQ(x => k + x)
      }
    } else setQ('')
  }, [open])
  const typed = q.trim().length > 0
  /* the lists follow the query deferred, so the field answers each key at once; every signal (921) can be found by its name,
     source or id, from two letters, at most SIG_MAX shown, best first */
  const dq = useDeferredValue(q.trim().toLowerCase())
  const sigIndex = useMemo(
    () =>
      (sigs.data?.signals || []).map(x => {
        const hay = `${x.label} ${x.sub} ${x.id}`
        const more = SIGNAL_WORDS.filter(([re]) => re.test(hay)).map(([, w]) => w)
        return { hay: [hay, ...more].join(' ').toLowerCase(), x }
      }),
    [sigs.data],
  )
  const sigHits = useMemo(
    () => (dq.length < 2 ? [] : search(sigIndex, dq, SIG_MAX, (a, b) => Math.abs(b.z ?? 0) - Math.abs(a.z ?? 0))),
    [dq, sigIndex],
  )
  const run = (r: Route, pick?: Pick) => {
    if (pick) saveRecent(pick)
    setOpen(false)
    go(r)
  }
  const openTerm = (k: TermKey) => {
    run({ v: 'glossary', term: k }, { k: 'term', id: k, label: TERMS[k].term })
  }
  const region = (id: string) => brief.regions.find(r => r.id === id)?.name || ''
  /* every place (places.json, asked for once the menu has opened); without it, the countries from countries.json and the
     watched bases as before */
  const pq = usePlaces(open)
  const fq = useMemo(() => fold(dq), [dq])
  const others = (p: PlaceRow) => [...(OTHER_NAMES[`${p.k}:${p.id}`] || []), ...(p.a || [])]
  /* all 25 theatres, the eight newer ones included, highest first; one is also found by its core countries ("mali" lists Central
     Sahel after Mali) */
  const theatreIndex = useMemo(() => {
    const core = (id: string) =>
      (pq.data?.places || []).filter(p => p.k === 'c' && p.r === 'core' && p.in?.includes(id)).map(p => p.n)
    /* a theatre that shares its page with its country is also found by the country's other names, since the country has no row */
    const twin = (id?: string) => {
      const p = id && pq.data?.places.find(x => x.k === 'c' && x.id === id)
      return p ? [p.n, p.id, ...others(p)] : []
    }
    return boardTheatres(brief)
      .sort(byLevel)
      .map(t => {
        const other = [...(OTHER_NAMES[`t:${t.id}`] || []), ...twin(t.country)]
        return {
          hay: fold([t.name, ...other, region(t.region), ...core(t.id), t.id].join(' ')),
          names: [t.name, t.id, ...other].map(fold),
          x: t,
        }
      })
  }, [brief, pq.data])
  const named = useMemo(() => search(theatreIndex, fq), [theatreIndex, fq])
  const placeRows = useMemo(
    () =>
      /* one place, one row: a country that shares its theatre's page is under Theatres */
      (pq.data?.places || [])
        .filter(x => x.k !== 'c' || !theatreOf(x.id))
        .map(x => ({
          hay: fold([x.n, ...others(x), x.id].join(' ').replace(/_/g, ' ')),
          names: [x.n, x.id, ...others(x)].map(fold),
          x,
        })),
    [pq.data],
  )
  const hitsOf = (k: PlaceRow['k']) =>
    fq.length >= 2
      ? search(
          placeRows.filter(i => i.x.k === k),
          fq,
          PLACE_MAX,
        )
      : ([] as PlaceRow[])
  const placeC = useMemo(() => hitsOf('c'), [placeRows, fq])
  /* the other name that matched, shown beside the name, when the name itself does not hold the query */
  const alias = (p: PlaceRow) =>
    fq.length >= 2 && !fold(p.n).includes(fq) ? others(p).find(x => fold(x).includes(fq)) : undefined
  /* a watched site keeps its radar state on the right, as the bases group showed */
  const watchedSite = useMemo(() => Object.fromEntries((live?.bases || []).map(b => [b.id, b.state])), [live])
  const placeS = useMemo(() => hitsOf('s'), [placeRows, fq])
  const placeL = useMemo(() => hitsOf('l'), [placeRows, fq])
  /* before typing: the bases that changed on radar; once typing: any base that matches, at most BASE_MAX */
  const baseIndex = useMemo(
    () => (live?.bases || []).map(b => ({ hay: `${b.name} site base ${b.side} ${b.id}`.toLowerCase(), x: b })),
    [live],
  )
  const bases = useMemo(
    () =>
      dq
        ? placeRows.length
          ? []
          : search(baseIndex, dq, BASE_MAX)
        : baseIndex
            .map(i => i.x)
            .filter(b => CHANGED.includes(b.state))
            .slice(0, 5),
    [baseIndex, dq, placeRows.length],
  )
  /* places (chokepoints and cities) and news reports: picking one opens its theatre and flies the map to it */
  type Place = { name: string; ll: [number, number]; theatre: string; kind: 'Chokepoint' | 'City' }
  const placeIndex = useMemo(
    () =>
      [
        ...(live?.chokepoints || []).map(c => ({ ...c, kind: 'Chokepoint' as const })),
        ...(live?.cities || []).map(c => ({ ...c, kind: 'City' as const })),
      ].map(x => ({ hay: `${x.name} ${x.kind}`.toLowerCase(), x: x as Place })),
    [live],
  )
  /* a chokepoint whose sea lane is already listed under Sea lanes is left out here, so "hormuz" lists the strait once */
  const places = useMemo(() => {
    if (dq.length < 2) return []
    const lanes = placeL.map(l => fold(l.n))
    return search(placeIndex, dq, 8).filter(
      p => p.kind !== 'Chokepoint' || !lanes.some(n => n.includes(fold(p.name)) || fold(p.name).includes(n)),
    )
  }, [placeIndex, dq, placeL])
  /* a place leads to the theatre that holds it: "hormuz" lists Iran under Theatres as well as the strait under Places */
  const theatres = useMemo(() => {
    const ids = new Set(named.map(t => t.id))
    const all = [...named, ...brief.theatres.filter(t => !ids.has(t.id) && places.some(p => p.theatre === t.id))]
    return dq ? all.slice(0, PLACE_MAX) : all
  }, [named, places, brief.theatres])
  const grades = useMemo(() => gradeAll(live?.incidents || []), [live])
  const repIndex = useMemo(
    () =>
      (live?.incidents || [])
        .filter(x => x.t && x.ll)
        .map(x => ({ hay: `${x.t} ${x.loc || ''} ${x.src || ''}`.toLowerCase(), x })),
    [live],
  )
  const reports = useMemo(
    () => (dq.length >= 3 ? search(repIndex, dq, 6, (a, b) => (b.d || '').localeCompare(a.d || '')) : []),
    [repIndex, dq],
  )
  const flyTo = (ll: [number, number], theatre: string | undefined, tab?: string) => {
    setOpen(false)
    if (theatre && brief.theatres.some(t => t.id === theatre)) go({ v: 'theatre', id: theatre, tab })
    else go({ v: 'map' })
    setTimeout(() => focusOnMap({ ll, zoom: 7 }), 350)
  }
  /* every country (countries.json, asked for once the menu has opened): from two letters, by name, ISO code or continent */
  const cq = useCountries(open)
  const countryIndex = useMemo(
    () =>
      (cq.data?.countries || [])
        .filter(x => !theatreOf(x.id))
        .map(x => ({ hay: `${x.name} ${x.iso2} ${x.id}`.toLowerCase(), x })),
    [cq.data],
  )
  const countryHits = useMemo(
    () => (pq.data || dq.length < 2 ? [] : search(countryIndex, dq, 6)),
    [countryIndex, dq, pq.data],
  )
  const termIndex = useMemo(
    () => TERM_ORDER.map(k => ({ hay: `${TERMS[k].term} glossary term`.toLowerCase(), x: k })),
    [],
  )
  const terms = useMemo(() => (dq ? search(termIndex, dq, 12) : []), [termIndex, dq])
  /* only: 'typed' is listed once its words are typed, not in the menu as it opens */
  type Act = { v: string; on: () => void; node: React.ReactNode; only?: 'typed' }
  /* Places, filtered, by the words for it: "critical countries", "countries at war", "sea lanes" */
  const list = (words: string, label: string, q: PlacesQuery): Act => ({
    v: words,
    only: 'typed',
    on: () => run({ v: 'places', q }),
    node: (
      <>
        <MapPin size={15} aria-hidden />
        {label}
        <span className="ml-auto text-2xs text-fg2 max-[459px]:hidden">in Places</span>
      </>
    ),
  })
  const lists: Act[] = [
    list('Critical countries most dangerous highest risk', 'Critical countries', {
      kind: 'country',
      level: 'critical',
    }),
    list('Countries at Watch or above risk level standing danger', 'Countries in standing danger: Watch or above', {
      kind: 'country',
      level: 'watch',
    }),
    list('Countries at war wars now', 'Countries at war', { kind: 'country', now: 'war' }),
    list('Theatres every theatre list', 'Every theatre', { kind: 'theatre' }),
    list('Sea lanes straits chokepoints canals shipping list', 'Every sea lane', { kind: 'lane' }),
    list('Sites bases airfields ports list', 'Every site', { kind: 'site' }),
  ]
  const acts: Act[] = [
    {
      v: 'World home board map watch',
      on: () => run({ v: 'brief' }),
      node: (
        <>
          <Globe size={15} aria-hidden />
          World
        </>
      ),
    },
    {
      v: 'Signals all signals',
      on: () => run({ v: 'signals' }),
      node: (
        <>
          <Activity size={15} aria-hidden />
          Signals
        </>
      ),
    },
    {
      v: 'Satellite ground sites bases fires heat sea lanes chokepoints',
      on: () => run({ v: 'ground' }),
      node: (
        <>
          <GroundIcon />
          Satellite<span className="ml-auto text-2xs text-fg2">sites, heat and sea lanes</span>
        </>
      ),
    },
    {
      v: 'Record track record model data health',
      on: () => run({ v: 'record' }),
      node: (
        <>
          <ClipboardCheck size={15} aria-hidden />
          Record<span className="ml-auto text-2xs text-fg2">the model's test, data health</span>
        </>
      ),
    },
    {
      v: 'Countries every country travel advice official alerts',
      on: () => run({ v: 'places', q: { kind: 'country' } }),
      node: (
        <>
          <Flag size={15} aria-hidden />
          Countries<span className="ml-auto text-2xs text-fg2 max-[459px]:hidden">advice and alerts, everywhere</span>
        </>
      ),
    },
    {
      v: 'Guide how to read glossary terms words meaning sources credits',
      on: () => run({ v: 'glossary' }),
      node: (
        <>
          <BookOpen size={15} aria-hidden />
          Guide<span className="ml-auto text-2xs text-fg2">how to read it, terms, sources</span>
        </>
      ),
    },
    {
      v: 'Wall mode spare screen full screen monitor',
      on: () => run({ v: 'wall' }),
      node: (
        <>
          <Monitor size={15} aria-hidden />
          Wall<span className="ml-auto text-2xs text-fg2 max-[459px]:hidden">Watch for a spare screen</span>
        </>
      ),
    },
    {
      v: 'Copy link to this page view share',
      on: () => {
        setOpen(false)
        copyLink()
      },
      node: (
        <>
          <Link2 size={15} aria-hidden />
          Copy link to this page
        </>
      ),
    },
    {
      v: 'Switch light or dark theme',
      on: () => {
        setOpen(false)
        toggleTheme()
      },
      node: (
        <>
          <Sun size={15} aria-hidden />
          Switch light or dark
        </>
      ),
    },
    {
      v: 'Settings preferences',
      on: () => {
        setOpen(false)
        openSettings()
      },
      node: (
        <>
          <SlidersHorizontal size={15} aria-hidden />
          Settings
        </>
      ),
    },
    /* the installed app has no Reload button of its own */
    {
      v: 'Refresh reload update latest run',
      on: () => location.reload(),
      node: (
        <>
          <RefreshCw size={15} aria-hidden />
          Refresh<span className="ml-auto text-2xs text-fg2">load the latest run</span>
        </>
      ),
    },
  ]
  const actHits = search(
    [...acts, ...lists].filter(a => dq || a.only !== 'typed').map(a => ({ hay: a.v.toLowerCase(), x: a })),
    dq,
  )
  /* the matching is ours, so the first item is selected here each time the results change: Enter opens the best match */
  const first =
    (typed && placeC[0] && `pc ${placeC[0].id}`) ||
    (typed && theatres[0] && `theatre ${theatres[0].id}`) ||
    (typed && placeL[0] && `pl ${placeL[0].id}`) ||
    (typed && placeS[0] && `ps ${placeS[0].id}`) ||
    (actHits[0] && actHits[0].v) ||
    (!typed && recent[0] && `recent ${recent[0].label} ${recent[0].k} ${recent[0].id}`) ||
    (theatres[0] && `theatre ${theatres[0].id}`) ||
    (places[0] && `place ${places[0].name}`) ||
    (countryHits[0] && `country ${countryHits[0].id}`) ||
    (bases[0] && `base ${bases[0].id}`) ||
    (sigHits[0] && `signal ${sigHits[0].id}`) ||
    (reports[0] && `report ${reports[0].t}`) ||
    (terms[0] && `term ${terms[0]}`) ||
    ''
  const [sel, setSel] = useState('')
  const pane = useRef<HTMLDivElement>(null)
  /* new words start the list at its top: it kept its old scroll, so the best answer could be marked out of sight */
  useEffect(() => {
    setSel(first)
    const id = requestAnimationFrame(() => pane.current?.scrollTo(0, 0))
    return () => cancelAnimationFrame(id)
  }, [first, dq])
  const pickRoute = (p: Pick): Route =>
    p.k === 'theatre'
      ? { v: 'theatre', id: p.id }
      : p.k === 'base'
        ? { v: 'site', id: p.id }
        : p.k === 'signal'
          ? { v: 'signal', id: p.id }
          : p.k === 'country'
            ? { v: 'country', id: p.id }
            : { v: 'glossary', term: p.id }
  const item =
    'flex min-h-11 cursor-pointer items-center gap-3 rounded-r2 px-3 py-2 text-sm text-fg2 data-[selected=true]:bg-s3 data-[selected=true]:text-fg'
  const side = 'num shrink-0 text-2xs text-fg2'
  const grp =
    '[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:!text-fg2 [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-3'
  return (
    <AnimatePresence>
      {open && (
        <m.div
          className="fixed inset-0 z-overlay grid place-items-start justify-center bg-black/50 px-3 pt-[10vh] max-[899px]:p-0"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: T.hover }}
          onClick={() => setOpen(false)}
        >
          <m.div
            ref={box}
            role="dialog"
            aria-modal="true"
            aria-label="Search and go to"
            initial={{ y: -6, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: T.leave, ease: EASE }}
            onClick={e => e.stopPropagation()}
            className="w-[min(640px,calc(100vw-24px))] overflow-hidden rounded-r3 border border-line2 bg-s1 shadow-[var(--shadow)] max-[899px]:h-[100dvh] max-[899px]:w-screen max-[899px]:rounded-none max-[899px]:border-0"
          >
            <Command label={`Search ${NAME}`} loop shouldFilter={false} value={sel} onValueChange={setSel}>
              <div className="flex items-center gap-3 border-b border-line px-4">
                <Search size={16} className="shrink-0 text-fg2" aria-hidden />
                <Command.Input
                  autoFocus
                  value={q}
                  onValueChange={setQ}
                  placeholder="Go to a theatre, country, site, signal or report"
                  className="h-12 min-w-0 flex-1 bg-transparent text-md text-fg outline-none placeholder:text-fg2"
                />
                {/* a way out you can press: Cancel on a phone, the esc key's label as a button on a laptop (proposal 26) */}
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close search"
                  className="tap shrink-0 rounded-r1 border border-edge px-2 py-1 font-mono text-2xs leading-none text-fg2 hover:border-fg3 hover:text-fg max-[899px]:hidden"
                >
                  esc
                </button>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="tap h-9 shrink-0 px-1 text-sm font-medium text-fg min-[900px]:hidden"
                >
                  Cancel
                </button>
              </div>
              <Command.List
                ref={pane}
                className="scroll-thin max-h-[min(56vh,520px)] overflow-y-auto p-2 max-[899px]:max-h-[calc(100dvh-49px)]"
              >
                {dq &&
                  !actHits.length &&
                  !theatres.length &&
                  !placeC.length &&
                  !placeS.length &&
                  !placeL.length &&
                  !countryHits.length &&
                  !places.length &&
                  !bases.length &&
                  !sigHits.length &&
                  !reports.length &&
                  !terms.length &&
                  !(dq.length >= 2 && sigs.isPending) && (
                    <div className="px-3 py-6 text-center text-xs leading-normal text-fg2" role="status">
                      Nothing matches “{q.trim()}”.
                      <br />
                      Try a country, a site, a source such as NOTAM, or a word such as tripwire.
                    </div>
                  )}
                {typed && placeC.length > 0 && (
                  <Command.Group heading="Countries" className={grp}>
                    {placeC.map(c => (
                      <Command.Item
                        key={c.id}
                        value={`pc ${c.id}`}
                        onSelect={() => run({ v: 'country', id: c.id }, { k: 'country', id: c.id, label: c.n })}
                        className={item}
                      >
                        <Flag size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">
                          {c.n}
                          {alias(c) && <span className="ml-2 text-2xs text-fg2">{alias(c)}</span>}
                        </span>
                        <span className="shrink-0 text-2xs text-fg2">Country</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {typed && theatres.length > 0 && (
                  <Command.Group heading="Theatres" className={grp}>
                    {theatres.map(t => (
                      <Command.Item
                        key={t.id}
                        value={`theatre ${t.id}`}
                        onSelect={() =>
                          run({ v: 'theatre', id: t.id }, { k: 'theatre', id: t.id, label: short(t.name) })
                        }
                        className={item}
                      >
                        <Globe size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">
                          {short(t.name)}
                          <span className="ml-2 text-2xs text-fg2">{region(t.region)}</span>
                        </span>
                        <span className={side}>{levelSay(t)}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {typed && placeL.length > 0 && (
                  <Command.Group heading="Sea lanes" className={grp}>
                    {placeL.map(x => (
                      <Command.Item
                        key={x.id}
                        value={`pl ${x.id}`}
                        onSelect={() => run({ v: 'lane', id: x.id })}
                        className={item}
                      >
                        <Waves size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{x.n}</span>
                        <span className="shrink-0 text-2xs text-fg2">Sea lane</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {typed && placeS.length > 0 && (
                  <Command.Group heading="Sites" className={grp}>
                    {placeS.map(b => (
                      <Command.Item
                        key={b.id}
                        value={`ps ${b.id}`}
                        onSelect={() => run({ v: 'site', id: b.id }, { k: 'base', id: b.id, label: b.n.split(',')[0] })}
                        className={item}
                      >
                        <Satellite size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{b.n}</span>
                        <span className="shrink-0 text-2xs text-fg2 max-[459px]:hidden">
                          {watchedSite[b.id] ? baseState(watchedSite[b.id])[0] : 'Site'}
                        </span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {actHits.length > 0 && (
                  <Command.Group heading="Go to" className={grp}>
                    {actHits.map(a => (
                      <Command.Item key={a.v} value={a.v} onSelect={a.on} className={item}>
                        {a.node}
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {!typed && recent.length > 0 && (
                  <Command.Group heading="Recent" className={grp}>
                    {recent.map(p => (
                      <Command.Item
                        key={'r' + p.k + p.id}
                        value={`recent ${p.label} ${p.k} ${p.id}`}
                        onSelect={() => (p.k === 'term' ? openTerm(p.id as TermKey) : run(pickRoute(p), p))}
                        className={item}
                      >
                        <History size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{p.label}</span>
                        <span className="text-2xs text-fg2">
                          {
                            { theatre: 'Theatre', base: 'Site', signal: 'Signal', term: 'Term', country: 'Country' }[
                              p.k
                            ]
                          }
                        </span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {!typed && theatres.length > 0 && (
                  <Command.Group heading="Theatres" className={grp}>
                    {theatres.map(t => (
                      <Command.Item
                        key={t.id}
                        value={`theatre ${t.id}`}
                        onSelect={() =>
                          run({ v: 'theatre', id: t.id }, { k: 'theatre', id: t.id, label: short(t.name) })
                        }
                        className={item}
                      >
                        <Globe size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">
                          {short(t.name)}
                          <span className="ml-2 text-2xs text-fg2">{region(t.region)}</span>
                        </span>
                        <span className={side}>{levelSay(t)}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {places.length > 0 && (
                  <Command.Group heading="On the map" className={grp}>
                    {places.map(p => (
                      <Command.Item
                        key={p.kind + p.name}
                        value={`place ${p.name}`}
                        onSelect={() => flyTo(p.ll, p.theatre)}
                        className={item}
                      >
                        <MapPin size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{p.name}</span>
                        <span className="shrink-0 text-2xs text-fg2">{p.kind}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {countryHits.length > 0 && (
                  <Command.Group heading="Countries" className={grp}>
                    {countryHits.map(c => (
                      <Command.Item
                        key={c.id}
                        value={`country ${c.id}`}
                        onSelect={() => run({ v: 'country', id: c.id }, { k: 'country', id: c.id, label: c.name })}
                        className={item}
                      >
                        <Flag size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{c.name}</span>
                        <span className="shrink-0 text-2xs text-fg2">
                          {c.alerts ? `${c.alerts} official ${c.alerts === 1 ? 'alert' : 'alerts'}` : 'Country'}
                        </span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {bases.length > 0 && (
                  <Command.Group heading={typed ? 'Bases' : 'Bases that changed on radar'} className={grp}>
                    {bases.map(b => (
                      <Command.Item
                        key={b.id}
                        value={`base ${b.id}`}
                        onSelect={() =>
                          run({ v: 'site', id: b.id }, { k: 'base', id: b.id, label: b.name.split(',')[0] })
                        }
                        className={item}
                      >
                        <Satellite size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{b.name}</span>
                        <span className="shrink-0 text-2xs text-fg2 max-[459px]:hidden">{baseState(b.state)[0]}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {sigHits.length > 0 && (
                  <Command.Group heading="Signals" className={grp}>
                    {sigHits.map(s => (
                      <Command.Item
                        key={s.id}
                        value={`signal ${s.id}`}
                        onSelect={() => run({ v: 'signal', id: s.id }, { k: 'signal', id: s.id, label: s.label })}
                        className={item}
                      >
                        <Activity size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{s.label}</span>
                        <span className="num shrink-0 text-2xs text-fg2">{s.z == null ? 'not scored' : fmtZ(s.z)}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {dq.length >= 2 && sigs.isPending && <Skeleton lines={2} />}
                {reports.length > 0 && (
                  <Command.Group heading="Reports" className={grp}>
                    {reports.map((x, i) => (
                      <Command.Item
                        key={i}
                        value={`report ${x.t}`}
                        onSelect={() => flyTo(x.ll, x.th, 'ground')}
                        className={item}
                      >
                        <Newspaper size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">{(x.t || '').replace(/ - [^-]*$/, '')}</span>
                        <span className="shrink-0 text-2xs text-fg2">{GRADE_WORD[grades.get(x) || 'single']}</span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
                {terms.length > 0 && (
                  <Command.Group heading="Terms" className={grp}>
                    {terms.map(k => (
                      <Command.Item key={k} value={`term ${k}`} onSelect={() => openTerm(k)} className={item}>
                        <BookOpen size={15} aria-hidden />
                        <span className="min-w-0 flex-1 truncate">
                          {TERMS[k].term}
                          <span className="ml-2 text-2xs text-fg2 max-[459px]:hidden">
                            {TERMS[k].says.split(/[.:]/)[0]}
                          </span>
                        </span>
                      </Command.Item>
                    ))}
                  </Command.Group>
                )}
              </Command.List>
              <div
                className="flex items-center gap-3 border-t border-line px-4 py-2 text-2xs text-fg2 max-[899px]:hidden pointer-coarse:hidden"
                aria-hidden
              >
                <span>
                  <kbd className="font-mono">↑</kbd> <kbd className="font-mono">↓</kbd> to move
                </span>
                <span className="inline-flex items-center gap-1">
                  <CornerDownLeft size={11} /> to open
                </span>
                <span>
                  <kbd className="font-mono">esc</kbd> to close
                </span>
              </div>
            </Command>
          </m.div>
        </m.div>
      )}
    </AnimatePresence>
  )
}
