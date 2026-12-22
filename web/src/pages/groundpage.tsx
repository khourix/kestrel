import { useMemo, useState, useEffect, useRef, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, Flame, MapPin } from 'lucide-react'
import { focusOnMap } from '../map/sat'
import {
  shortDate,
  dayYear,
  fmtZ,
  short,
  heatColour,
  routeHref,
  useLiveMap,
  type Brief,
  type LiveMap,
  type Route,
  type MapBase,
  type MapFire,
  type LonLat,
} from '../data/data'
import { Tabs, Failed, Explain, Shape, Lnk, Door, Opening, Spark } from '../components/ui'
import { siteCounts, siteWords } from '../data/facts'
import { usePrefs, fmtDist } from '../app/settings'
import { rankBase, plainDates, fireWord, Compare, BasePeek, BaseCell, SitePic, KIND } from './ground'
import { useParam } from '../app/param'
import { StatusFilter, Pager, usePager, useArrowKeys } from '../components/pane'
import { VList } from '../components/vlist'
import { NAME } from '../data/brand'

/* Satellite (at /ground/, its address since before it was renamed): every watched site as a gallery, the unusual fires the imagery review checked on Sentinel-2, and what the map data
   holds near each sea chokepoint. Everything here reads map/live.json. */

type Go = (r: Route, replace?: boolean) => void
const CHANGED = ['out', 'in', 'changed']
/* One screen (proposal 8): Sites, Sea lanes and Heat are tabs of the page. Sites opens with a bar that counts every site by state,
   whose words filter; then the sites that changed at the last pass, as named pictures; then every other site as a list that sorts, a
   row a site: 155 pictures the size of a fingernail, with no names, could not be read. The picked site is in a pane on the right,
   where ← → move to the next. On a phone (proposal 23) it is one page in the same order, and a site opens as its own page. */
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const STATES: { k: string; word: string; title: string; tone: string; open?: boolean; of: (b: MapBase) => boolean }[] =
  [
    { k: 'out', word: 'far fewer', title: 'Far fewer than usual', tone: 'var(--z3)', of: b => b.state === 'out' },
    {
      k: 'in',
      word: 'far more',
      title: 'Far more than usual',
      tone: 'color-mix(in srgb, var(--z3) 70%, var(--z2))',
      of: b => b.state === 'in',
    },
    {
      k: 'changed',
      word: 'one pass differed',
      title: 'Changed at the last pass',
      tone: 'var(--z2)',
      of: b => b.state === 'changed',
    },
    { k: 'normal', word: 'as usual', title: 'As usual', tone: 'var(--fg3)', of: b => b.state === 'normal' },
    { k: 'optical', word: 'optical only', title: 'Optical only', tone: 'var(--cool)', of: b => b.state === 'optical' },
    {
      k: 'nodata',
      word: 'no recent pass',
      title: 'No recent pass',
      tone: 'transparent',
      open: true,
      of: b => !['out', 'in', 'changed', 'normal', 'optical'].includes(b.state),
    },
  ]
const SHOWS = ['changed', ...STATES.map(s => s.k)]
/* the list's orders: the first press of a column gives the one named here, a second turns it round (a minus in the address) */
const ORDERS = {
  usual: 'Furthest from usual first',
  name: 'Name, A to Z',
  theatre: 'By theatre',
  kind: 'By kind',
  last: 'Latest pass first',
} as const
type Order = keyof typeof ORDERS
const ORDER_KEYS = Object.keys(ORDERS) as Order[]
const noPass = (b: MapBase) => b.state === 'nodata'
type GTab = 'bases' | 'chokepoints' | 'heat'
export function GroundView({
  brief,
  live,
  go,
  phone = false,
}: {
  brief: Brief
  live?: LiveMap
  go: Go
  phone?: boolean
}) {
  const lq = useLiveMap() // the same query the shell holds: here for its error
  const [tab, setTab] = useParam<GTab>('tab', 'bases', ['chokepoints', 'heat'])
  const [f, setF] = useParam<string | null>('show', null, SHOWS)
  const [th, setTh] = useState<string>('all')
  const bases = live?.bases || []
  const inTh = useMemo(() => bases.filter(b => th === 'all' || b.theatres.includes(th)), [bases, th])
  const shown = useMemo(
    () =>
      inTh
        .filter(b => !f || (f === 'changed' ? CHANGED.includes(b.state) : STATES.find(s => s.k === f)!.of(b)))
        .sort((a, b) => rankBase(b) - rankBase(a) || a.name.localeCompare(b.name)),
    [inTh, f],
  )
  const known = useMemo(() => brief.theatres.map(t => t.id), [brief])
  const thName = useMemo(
    () => new Map([...brief.theatres, ...(brief.newer || [])].map(t => [t.id, short(t.name)] as const)),
    [brief],
  )
  const theatresOf = (b: MapBase) => b.theatres.map(t => thName.get(t) || t).join(', ')
  const [sortKey, setSort] = useParam<string>(
    'sort',
    'usual',
    ORDER_KEYS.flatMap(k => [k, `-${k}`]),
  )
  const by = sortKey.replace(/^-/, '') as Order,
    dir = sortKey.startsWith('-') ? -1 : 1
  const cards = shown.filter(b => CHANGED.includes(b.state))
  const rest = useMemo(() => {
    const key = (b: MapBase): string | number =>
      by === 'usual'
        ? -Math.abs(b.z || 0)
        : by === 'theatre'
          ? theatresOf(b)
          : by === 'kind'
            ? KIND[b.kind] || b.kind
            : by === 'last'
              ? -Date.parse(b.last || '')
              : b.name
    /* a site with nothing in the column sorts last whichever way it runs */
    const blank = (b: MapBase) => (by === 'usual' && (noPass(b) || b.z == null)) || (by === 'last' && !b.last)
    return shown
      .filter(b => !CHANGED.includes(b.state))
      .sort((a, b) => {
        const x = key(a),
          y = key(b)
        return Number(blank(a)) - Number(blank(b)) || (x < y ? -1 : x > y ? 1 : 0) * dir || a.name.localeCompare(b.name)
      })
  }, [shown, by, dir, thName])
  const order = useMemo(() => [...shown.filter(b => CHANGED.includes(b.state)), ...rest], [shown, rest])
  const [pick, setPick] = useState<string | null>(null)
  const cur = pick && order.some(b => b.id === pick) ? pick : (order[0]?.id ?? null)
  const at = cur ? order.findIndex(b => b.id === cur) : -1
  const step = (d: number) => order.length && setPick(order[(at + d + order.length) % order.length].id)
  useArrowKeys(
    !phone && tab === 'bases' && order.length > 1,
    () => step(-1),
    () => step(1),
  )
  const ths = useMemo(
    () =>
      brief.theatres
        .map(t => [t.id, short(t.name), siteCounts(bases, t.id, known)] as const)
        .filter(x => x[2].own + x[2].shared > 0),
    [brief, bases, known],
  )
  const nChecks = useMemo(
    () => new Set((live?.fires || []).filter(x => x.images?.a).map(x => x.images!.a)).size,
    [live],
  )
  /* the opening (audit B4): what the ground shows today, worked out from map/live.json; the per-tab notes fold under it */
  const seen = bases.filter(b => b.thumb && b.state !== 'nodata').length,
    nCh = bases.filter(b => CHANGED.includes(b.state)).length
  const opening = live && (
    <Opening
      sentence={`${plural(bases.length, 'site is', 'sites are')} watched on satellite radar and ${seen} have a recent picture${nChecks ? ';' : ', and'} ${nCh ? `${plural(nCh, 'site', 'sites')} changed at the last pass` : 'none changed at the last pass'}${nChecks ? `, and ${plural(nChecks, 'heat report was', 'heat reports were')} checked on Sentinel-2` : ''}.`}
      how={
        <>
          Sentinel-1 radar passes most sites every two to three days, and a pass is compared with the site's own usual:
          a ring marks a site that changed. Heat from NASA VIIRS that looked unusual is checked on a Sentinel-2 picture
          for burnt ground. Sea lanes lists what the map data holds near each strait. A picture is evidence to look at,
          not a verdict.
        </>
      }
    />
  )
  const tabs = (
    <Tabs
      variant="seg"
      label="Satellite"
      value={tab}
      onChange={setTab}
      tabs={[
        [
          'bases',
          <>
            Sites <span className="num font-normal">{bases.length}</span>
          </>,
        ],
        [
          'chokepoints',
          <>
            Sea lanes <span className="num font-normal">{live?.chokepoints?.length ?? 0}</span>
          </>,
        ],
        /* no tab for an empty page; a link that names it still finds it, with the words that say why it is empty */
        ...(nChecks || tab === 'heat'
          ? ([
              [
                'heat',
                <>
                  Heat <span className="num font-normal">{nChecks}</span>
                </>,
              ],
            ] as [GTab, ReactNode][])
          : []),
      ]}
    />
  )
  const select = (
    <select
      value={th}
      onChange={e => setTh(e.target.value)}
      aria-label="Theatre"
      className="h-8 pointer-coarse:h-11 min-w-0 shrink-0 max-[599px]:w-full rounded-r2 border border-line bg-s1 px-2 text-xs text-fg"
    >
      <option value="all">All theatres</option>
      {ths.map(([id, n, c]) => (
        <option key={id} value={id}>
          {n} ({siteWords(c)})
        </option>
      ))}
    </select>
  )
  const curB = order.find(b => b.id === cur)
  const pane = cur && (
    <BasePeek
      id={cur}
      mb={curB}
      go={go}
      place={
        CHANGED.includes(curB?.state || '')
          ? `Changed, ${cards.findIndex(b => b.id === cur) + 1} of ${cards.length}`
          : `${at + 1} of ${order.length}`
      }
      prev={() => step(-1)}
      next={() => step(1)}
    />
  )
  /* what the list under the cards holds: every site that did not change, or the one state picked above */
  const restTitle =
    f && f !== 'changed' ? STATES.find(s => s.k === f)!.title : cards.length ? 'Every other site' : 'Every site'
  const cardsHead = (
    <h2 className="eyebrow mb-2">
      Changed at the last pass <b className="ml-1 text-fg">{cards.length}</b>
    </h2>
  )
  const restHead = (
    <h2 className="eyebrow min-w-0">
      {restTitle} <b className="ml-1 text-fg">{rest.length}</b>
    </h2>
  )
  const cols: [Order, string][] = [
    ['name', 'Site'],
    ['theatre', 'Theatre'],
    ['kind', 'Kind'],
    ['usual', 'From usual'],
    ['last', 'Last pass'],
  ]
  /* one scroll holds the cards and the list, so the cards never squeeze it on a short screen */
  const sheet = (
    <div className="scroll-thin -mr-2 min-h-0 flex-1 overflow-y-auto pr-2" data-keep-scroll>
      {cards.length > 0 && (
        <section aria-label="Changed at the last pass" className="px-1 pb-5">
          {cardsHead}
          <ul className="grid grid-cols-[repeat(auto-fill,minmax(132px,1fr))] gap-x-3 gap-y-4 pt-1">
            {cards.map(b => (
              <li key={b.id}>
                <BaseCell b={b} go={go} onPick={() => setPick(b.id)} on={cur === b.id} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {rest.length > 0 && (
        <section aria-label={restTitle}>
          <div className="sticky top-0 z-raised border-b border-line bg-s1 px-1">
            {restHead}
            <div className={`grid items-center gap-3 ${ROW}`}>
              <span />
              {cols.map(([k, w]) => (
                <button
                  key={k}
                  type="button"
                  aria-pressed={by === k}
                  aria-label={`Sort by ${w.toLowerCase()}${by === k ? (dir === 1 ? `, now ${ORDERS[k].toLowerCase()}` : ', now the other way round') : ''}`}
                  onClick={() => setSort(by === k && dir === 1 ? `-${k}` : k)}
                  className={`flex min-h-8 min-w-0 items-center gap-1 text-left text-2xs ${by === k ? 'text-fg' : 'text-fg3 hover:text-fg'}`}
                >
                  <span className="truncate">{w}</span>
                  {by === k && (dir === 1 ? <ArrowDown size={11} aria-hidden /> : <ArrowUp size={11} aria-hidden />)}
                </button>
              ))}
            </div>
          </div>
          <ul>
            {rest.map(b => (
              <li key={b.id} className="border-b border-line">
                <button
                  type="button"
                  onClick={() => setPick(b.id)}
                  aria-pressed={cur === b.id}
                  ref={el => {
                    /* the arrow keys walk the list: the picked row stays in view under the pinned head */
                    if (pick && cur === b.id) el?.scrollIntoView({ block: 'nearest' })
                  }}
                  className={`group grid h-10 w-full scroll-mt-14 items-center gap-3 px-1 text-left text-xs transition-colors duration-hover ${ROW} ${cur === b.id ? 'bg-s3 text-fg' : 'text-fg2 hover:bg-s2'}`}
                >
                  <SitePic b={b} word={false} className="h-7 w-9 overflow-hidden rounded-r1" />
                  <span className="truncate font-medium text-fg">{b.name.split(',')[0]}</span>
                  <span className="truncate">{theatresOf(b)}</span>
                  <span className="truncate">{KIND[b.kind] || b.kind}</span>
                  <FromUsual b={b} />
                  <span className="num text-fg3">{b.last ? dayYear(b.last) : '–'}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
  const body = !live ? (
    lq.isError ? (
      <Failed
        what="the map data"
        error={lq.error}
        retry={() => lq.refetch()}
        back={['Back to World', () => go({ v: 'brief' })]}
        className=""
      />
    ) : (
      <Shape kind="tiles" n={12} />
    )
  ) : tab === 'chokepoints' ? (
    <Chokepoints live={live} brief={brief} go={go} phone={phone} />
  ) : tab === 'heat' ? (
    <Heat live={live} brief={brief} go={go} phone={phone} />
  ) : (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <StatusFilter
        label="Sites by state"
        value={f}
        onChange={setF}
        parts={STATES.map(s => ({ k: s.k, n: inTh.filter(s.of).length, word: s.word, tone: s.tone, open: s.open }))}
      />
      {phone ? (
        <>
          {cards.length > 0 && (
            <section aria-label="Changed at the last pass">
              {cardsHead}
              <ul className="grid grid-cols-2 gap-x-3 gap-y-4 px-0.5 pt-1 min-[480px]:grid-cols-3 min-[700px]:grid-cols-4">
                {cards.map(b => (
                  <li key={b.id}>
                    <BaseCell b={b} go={go} />
                  </li>
                ))}
              </ul>
            </section>
          )}
          {rest.length > 0 && (
            <section aria-label={restTitle} className="mt-3">
              <div className="mb-1 flex items-center justify-between gap-3">
                {restHead}
                <label className="relative flex h-11 shrink-0 items-center">
                  <ArrowUpDown size={14} aria-hidden className="pointer-events-none absolute left-3 text-fg2" />
                  <select
                    aria-label="Sort by"
                    value={sortKey}
                    onChange={e => setSort(e.target.value)}
                    className="h-11 w-48 truncate rounded-r2 border border-line bg-s1 pl-8 pr-1 text-xs text-fg2"
                  >
                    {ORDER_KEYS.map(k => (
                      <option key={k} value={k}>
                        {ORDERS[k]}
                      </option>
                    ))}
                    {dir === -1 && <option value={sortKey}>{ORDERS[by]}, reversed</option>}
                  </select>
                </label>
              </div>
              <VList
                items={rest}
                rowH={64}
                phone
                label={restTitle}
                keyOf={b => b.id}
                row={b => (
                  <Lnk
                    to={{ v: 'site', id: b.id }}
                    go={go}
                    className="group grid h-16 grid-cols-[48px_minmax(0,1fr)_auto] items-center gap-3 border-t border-line text-xs"
                  >
                    <SitePic b={b} word={false} className="h-10 w-12 overflow-hidden rounded-r1" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-fg">{b.name.split(',')[0]}</span>
                      <span className="block truncate text-2xs text-fg2">
                        {[theatresOf(b), KIND[b.kind] || b.kind].join(' · ')}
                      </span>
                    </span>
                    <FromUsual b={b} />
                  </Lnk>
                )}
              />
            </section>
          )}
        </>
      ) : (
        <div className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)_minmax(360px,32%)] gap-3">
          <div className="flex min-h-0 flex-col rounded-r3 border border-line bg-s1 p-4">{sheet}</div>
          {/* on a short screen the pane scrolls rather than cut the words and the way on under the picture */}
          <aside
            aria-label="The picked site"
            className="scroll-thin min-h-0 overflow-y-auto rounded-r3 border border-line bg-s1 p-4"
          >
            {pane || (
              <p className="text-xs text-fg3">
                No site matches.{' '}
                {(f || th !== 'all') && (
                  <button
                    type="button"
                    className="tap lnk"
                    onClick={() => {
                      setF(null)
                      setTh('all')
                    }}
                  >
                    Clear the filter
                  </button>
                )}
              </p>
            )}
          </aside>
        </div>
      )}
    </div>
  )
  if (phone)
    return (
      <div className="px-3 pb-4 pt-3">
        <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-lg font-semibold leading-none tracking-tighter">Satellite</h1>
          {tabs}
          {tab === 'bases' && <span className="ml-auto max-[599px]:w-full">{select}</span>}
        </div>
        {opening && <div className="mb-3">{opening}</div>}
        {body}
        <Door
          to={{ v: 'record' }}
          go={go}
          label="Record"
          sub={`How ${NAME} has done: the model's test and what it cannot see`}
        />
      </div>
    )
  return (
    <div className={`flex h-full min-h-0 flex-col ${phone ? 'px-3 pb-2 pt-3' : 'px-5 pb-4 pt-4'}`}>
      <div className="mb-3 flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2">
        <h1 className={`font-semibold leading-none tracking-tighter ${phone ? 'text-lg' : 'text-xl'}`}>Satellite</h1>
        {tabs}
        {tab === 'bases' && <span className="ml-auto">{select}</span>}
      </div>
      {opening && <div className="-mt-1 mb-3 shrink-0">{opening}</div>}
      {body}
    </div>
  )
}

/* the list's columns: the picture, then the five that sort */
const ROW = 'grid-cols-[36px_minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,.8fr)_112px_76px]'
/* how far the latest pass is from the site's own usual, after its last passes as a line; a site with no recent pass says so there */
const FromUsual = ({ b }: { b: MapBase }) =>
  noPass(b) || b.z == null ? (
    <span className="text-2xs text-fg3">{b.state === 'optical' ? 'Optical only' : 'No recent pass'}</span>
  ) : (
    <span className="flex items-center justify-between gap-2">
      <Spark v={b.radar} w={56} h={14} stroke="var(--fg3)" dot="var(--fg2)" variant="line" />
      <span className="num w-9 text-right text-fg">{fmtZ(b.z)}</span>
    </span>
  )

/* ---------------------------------------------------------------- heat checked on Sentinel-2 */
/* firereview.py measures the burnt ground (dNBR 0.27 or more) over the central kilometre between a clear picture before and after */
const VERDICT: Record<string, [string, string]> = {
  scar: ['Burn scar', 'at least 1 hectare of ground burnt'],
  unclear: ['Unclear', 'between 0.2 and 1 hectare burnt, or no clear picture from before'],
  none: ['No burn scar', 'under 0.2 hectares burnt'],
}
const openFire = (f: MapFire, go: Go) => {
  go({ v: 'map' })
  setTimeout(() => focusOnMap({ kind: 'fire', x: f }), 80)
}

/* one card per check: VIIRS sees a fire as several hot spots over days, and the review checks a cluster once, so the hot spots that
   share a picture are one check. A place can be checked more than once (on different days, or a neighbouring cluster): checks are
   counted apart from places, a place being the named site, else the cluster (its id in the picture's name, without the date) */
type Checked = { f: MapFire; spots: number; first: string; last: string; mw: number; day: string; place: string }
const checkDay = (src: string) => src.match(/_(\d{4}-\d{2}-\d{2})_a\.\w+$/)?.[1]
const clusterOf = (src: string) => src.replace(/^.*\//, '').replace(/_\d{4}-\d{2}-\d{2}_a\.\w+$/, '')
function Heat({ live, brief, go, phone }: { live: LiveMap; brief: Brief; go: Go; phone: boolean }) {
  const checks = useMemo(() => {
    const by = new Map<string, MapFire[]>()
    for (const f of live.fires || [])
      if (f.images && f.images.a && VERDICT[f.images.v]) by.set(f.images.a, [...(by.get(f.images.a) || []), f])
    return [...by.entries()]
      .map(([a, fs]): Checked => {
        const f = [...fs].sort((x, y) => y.score - x.score || y.mw - x.mw)[0],
          ds = fs.map(x => x.date).sort()
        return {
          f,
          spots: fs.length,
          first: ds[0],
          last: ds[ds.length - 1],
          mw: Math.max(...fs.map(x => x.mw)),
          day: checkDay(a) || ds[ds.length - 1],
          place: f.site || clusterOf(a),
        }
      })
      .sort((a, b) => b.last.localeCompare(a.last) || b.f.score - a.f.score)
  }, [live])
  const n = (v: string) => checks.filter(p => p.f.images!.v === v).length
  const places = new Set(checks.map(c => c.place)).size
  const spots = checks.reduce((a, p) => a + p.spots, 0)
  const [box, w] = useWidthOf()
  const per = phone ? 1 : Math.max(1, Math.floor((w + 16) / 288)) * 1
  const p = usePager(checks, phone ? Math.max(1, checks.length) : per)
  return (
    <section aria-labelledby="g-heat" className={phone ? 'flex flex-col' : 'flex min-h-0 flex-1 flex-col'}>
      <h2 id="g-heat" className="sr-only">
        Heat with a satellite picture
      </h2>
      {checks.length === 0 ? (
        <p className="mt-2 text-xs text-fg3">No unusual fire has a Sentinel-2 check in this data run.</p>
      ) : (
        <>
          <p className="shrink-0 max-w-[90ch] text-xs leading-normal text-fg2">
            {plural(checks.length, 'check', 'checks')} at {plural(places, 'place', 'places')} with unusual heat (
            {plural(spots, 'hot spot', 'hot spots')} seen by NASA VIIRS) compare a clear Sentinel-2 picture from after
            the fire with one from before, where there was one: {n('scar')} {n('scar') === 1 ? 'shows' : 'show'} a{' '}
            <Explain k="scar">burn scar</Explain>, {n('unclear')} {n('unclear') === 1 ? 'is' : 'are'} unclear and{' '}
            {n('none')} {n('none') === 1 ? 'shows' : 'show'} no burn scar. The verdict is an automatic reading, not a
            person's: it measures how much ground turned dark in short-wave infrared over the central kilometre. A burn
            scar shows that something burned, not what caused it.
          </p>
          <ul
            ref={box}
            className={`mt-3 grid content-start gap-4 ${phone ? '' : 'min-h-0 flex-1 overflow-hidden'}`}
            style={{ gridTemplateColumns: `repeat(${per}, minmax(0, 1fr))` }}
          >
            {p.slice.map(({ f, spots, first, last, mw, day }) => {
              const im = f.images!,
                [v, means] = VERDICT[im.v],
                place = f.site ? `Near ${f.site}` : fireWord(f.class),
                th = brief.theatres.find(t => t.id === f.theatre)
              return (
                <li key={im.a} className="min-w-0 rounded-r3 border border-line bg-s1 p-3">
                  <Compare
                    before={im.b && im.bd ? { src: im.b, date: im.bd } : null}
                    after={{ src: im.a, date: im.ad || f.date }}
                    what="Sentinel-2 picture"
                    name={`${place}, ${shortDate(day)}`}
                    className=""
                    lazy
                    words={['Before', 'After']}
                  />
                  <div className="px-0.5 pt-2">
                    <h3 className="flex items-start gap-2 text-xs font-medium leading-snug text-fg">
                      <Flame
                        size={13}
                        aria-hidden
                        className="mt-0.5 shrink-0"
                        style={{ color: heatColour(f.score, f.class) }}
                      />
                      <span className="min-w-0">
                        {place}
                        <span className="num font-normal text-fg2">, {shortDate(day)}</span>
                      </span>
                    </h3>
                    <p className="num mt-0.5 text-2xs text-fg3">
                      {[
                        th ? short(th.name) : '',
                        first === last
                          ? first === day
                            ? ''
                            : `seen ${shortDate(first)}`
                          : `seen ${shortDate(first)} to ${shortDate(last)}`,
                        `${spots > 1 ? 'strongest ' : ''}${Math.round(mw)} MW`,
                        spots > 1 ? plural(spots, 'hot spot', 'hot spots') : f.night ? 'night' : '',
                      ]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                    <p className="mt-1 text-2xs leading-normal text-fg">
                      <b className="font-medium">{v}</b>
                      <span className="text-fg2">: {means}.</span>
                    </p>
                    {f.why && <p className="mt-1 line-clamp-3 text-2xs leading-normal text-fg3">{plainDates(f.why)}</p>}
                    <a
                      href={routeHref({ v: 'map' })}
                      onClick={e => {
                        if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                        e.preventDefault()
                        openFire(f, go)
                      }}
                      className="lnk mt-1 inline-block text-2xs"
                    >
                      Show it on the map
                    </a>
                  </div>
                </li>
              )
            })}
          </ul>
          <div className="mt-2 flex shrink-0 items-center justify-between gap-3">
            <p className="text-2xs text-fg3">Pictures 2.5 km across. Contains modified Copernicus Sentinel data.</p>
            {!phone && <Pager {...p} label="checks" keys />}
          </div>
        </>
      )}
    </section>
  )
}

/* ---------------------------------------------------------------- chokepoints */
/* counts of what the map data holds near each strait, within NM nautical miles: the hubs' sampling circles are 120 to 250 nm
   (config.HUBS), and 150 nm reaches the approaches without taking in the next strait */
const NM = 150
const nmBetween = (a: LonLat, b: LonLat) => {
  const R = 3440.065,
    r = Math.PI / 180,
    dLat = (b[1] - a[1]) * r,
    dLon = (b[0] - a[0]) * r
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)))
}
const openPlace = (ll: LonLat, go: Go) => {
  go({ v: 'map' })
  setTimeout(() => focusOnMap({ kind: 'place', ll, zoom: 5.6 }), 80)
}

function Chokepoints({ live, brief, go, phone }: { live: LiveMap; brief: Brief; go: Go; phone: boolean }) {
  const rows = useMemo(
    () =>
      (live.chokepoints || []).map(c => {
        const near = <T extends { ll: LonLat | null }>(xs: T[] | undefined) =>
          (xs || []).filter(x => x.ll && nmBetween(c.ll, x.ll) <= NM)
        const dark = near(live.darkShips)
        /* dark ships and loitering come only from Global Fishing Watch's waters boxes: outside them a 0 would read as calm, so those
       rows are left out and a line says they are not covered (data without the flag: not covered) */
        const gfw = c.gfw === true
        return {
          c,
          gfw,
          counts: [
            [near(live.ships).length, 'military and coast-guard ships', ''],
            ...(gfw
              ? [
                  [
                    dark.reduce((s, x) => s + (x.count || 0), 0),
                    'ships dark on radar',
                    dark.length ? `in ${plural(dark.length, 'radar area', 'radar areas')}` : '',
                  ],
                  [near(live.loitering).length, 'loitering carrier vessels', ''],
                ]
              : []),
            [near(live.warnings).length, 'sea warnings', ''],
            [near(live.incidents).length, 'news reports', '(unverified)'],
          ] as [number, string, string][],
        }
      }),
    [live],
  )
  const { units } = usePrefs().prefs
  if (!rows.length) return null
  return (
    <section aria-labelledby="g-choke" className={phone ? 'flex flex-col' : 'flex min-h-0 flex-1 flex-col'}>
      <h2 id="g-choke" className="sr-only">
        Sea lanes
      </h2>
      <p className="shrink-0 max-w-[110ch] text-xs leading-normal text-fg2">
        What the map data holds within {fmtDist(NM, units)} of each strait or canal. These are counts now, with no usual
        level to compare them with yet, so none of them is marked as unusual.
        <span className="mt-1 block text-2xs text-fg3">
          Military and coast-guard ships: US Navy positions from USNI News (approximate, weekly) and military or
          law-enforcement ships heard on AIS. Dark ships and loitering carrier vessels are from Global Fishing Watch,
          about five days behind, and only in the waters it is asked about. Sea warnings are NGA navigational warnings.
          News reports are unverified.
        </span>
      </p>
      <ul
        className={`mt-3 grid gap-3 ${phone ? 'grid-cols-1' : 'min-h-0 flex-1 grid-cols-4 content-start overflow-y-auto'}`}
      >
        {rows.map(({ c, gfw, counts }) => {
          const th = brief.theatres.find(t => t.id === c.theatre),
            empty = counts.every(x => !x[0])
          return (
            <li key={c.name} className="flex flex-col rounded-r3 border border-line bg-s1 px-4 pb-3 pt-3">
              <h3 className="text-sm font-medium text-fg">{c.name}</h3>
              <p className="text-2xs text-fg3">
                {th ? short(th.name) : ''}
                {th ? ' · ' : ''}within {fmtDist(NM, units)}
              </p>
              {empty ? (
                <p className="mt-2 text-2xs text-fg3">Nothing in the map data within {fmtDist(NM, units)} now.</p>
              ) : (
                <dl className="mt-2">
                  {counts.map(([n, what, src]) => (
                    <div
                      key={what}
                      className="flex items-baseline justify-between gap-3 border-t border-line py-1 first:border-0"
                    >
                      <dt className="min-w-0 text-2xs leading-snug text-fg2">
                        {what === 'ships dark on radar' ? (
                          <Explain k="dark">ships dark on radar</Explain>
                        ) : what === 'loitering carrier vessels' ? (
                          <Explain k="loiter">loitering carrier vessels</Explain>
                        ) : (
                          what
                        )}
                        {src && <span className="text-fg3"> {src}</span>}
                      </dt>
                      <dd className="num shrink-0 text-md font-medium text-fg">{n}</dd>
                    </div>
                  ))}
                </dl>
              )}
              {!gfw && (
                <p className="mt-1 text-2xs leading-normal text-fg3">Dark ships and loitering are not covered here.</p>
              )}
              <span className="flex-1" />
              <a
                href={routeHref({ v: 'map' })}
                onClick={e => {
                  if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                  e.preventDefault()
                  openPlace(c.ll, go)
                }}
                className="lnk mt-2 inline-flex items-center gap-1 self-start text-2xs"
              >
                <MapPin size={12} aria-hidden />
                Show on the map
              </a>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/* the width of a list, kept as it resizes, so a page holds as many cards as fit across */
function useWidthOf(): [React.RefObject<HTMLUListElement | null>, number] {
  const ref = useRef<HTMLUListElement>(null),
    [w, setW] = useState(1100)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const f = () => setW(el.clientWidth)
    f()
    const ro = new ResizeObserver(f)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return [ref, w]
}
