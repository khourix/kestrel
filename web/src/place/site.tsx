/* The site dossier (KESTREL_SPEC.md 8.5, K7): a watched base in the place shell. The head says SITE · QATAR above the name, with the
   country and its theatres as chips; then the lead, and two tabs. Overview: the before-and-after slider on the radar image beside
   the count on each pass, what radar shows, the bases tripwire at this site and why it is watched. History: each part's count on
   every pass against its usual range. Moved out of pages/ground.tsx (BaseView), where the Ground page keeps its own peek. A site
   bases.json lists but no run watches opens too, and says so. */
import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  asset,
  short,
  useSite,
  usePlaces,
  type BaseFile,
  type BasePart,
  type Brief,
  type LiveMap,
  type MapBase,
  type Pic,
  type Route,
} from '../data/data'
import { Lnk, Spark, Tabs, Tag, Door } from '../components/ui'
import { Tile } from '../pages/views'
import { NoSuch } from '../pages/notfound'
import { Compare, PassTile, PART_TITLE, KIND, baseMark, baseWord, plainDates, rankBase, whyText } from '../pages/ground'
import { PlaceHead, PlaceShell, useHeadFocus } from './shell'
import { Absent, FollowButton, TripwirePanel } from './parts'
import { followKey } from '../app/follow'

import { useParam } from '../app/param'
type Go = (r: Route, replace?: boolean) => void
const coords = (ll: [number, number]) => (
  <span className="font-mono">
    {ll[1].toFixed(3)}, {ll[0].toFixed(3)}
  </span>
)
const SITE_TABS = [
  ['now', 'Overview'],
  ['history', 'History'],
] as const
type SiteTab = (typeof SITE_TABS)[number][0]

export function SiteDossier({
  id,
  brief,
  live,
  go,
  phone = false,
}: {
  id: string
  brief: Brief
  live?: LiveMap
  go: Go
  phone?: boolean
}) {
  const q = useSite(id)
  const places = usePlaces()
  const [tab, setTab] = useParam<SiteTab>('tab', 'now', ['history'])
  const headRef = useHeadFocus('site/' + id)
  const mb = live?.bases.find(b => b.id === id)
  const row = places.data?.places.find(p => p.k === 's' && p.id === id)
  const b = q.data
  const th = (b?.theatres || mb?.theatres || row?.in || [])[0]
  const thName = th ? short(brief.theatres.find(t => t.id === th)?.name || th) : null
  const region = th ? brief.regions.find(r => r.theatres.includes(th))?.name : undefined
  const back: Route = th ? { v: 'theatre', id: th, tab: 'ground' } : { v: 'brief' }
  const full = b?.name || mb?.name || row?.n || 'Site'
  const name = full.split(',')[0]
  const crumbs: [string, Route?][] = [
    ['World', { v: 'brief' }],
    ...(region ? [[region] as [string]] : []),
    ...(th && thName ? [[thName, { v: 'theatre', id: th, tab: 'ground' }] as [string, Route]] : []),
    [name],
  ]
  const missing = q.isError && /HTTP 404/.test(String(q.error))
  /* a site no run watches: listed in places.json, but with no file and no point on the map */
  const unwatched = missing && !mb && !!row
  if (missing && !mb && !row && !places.isPending) return <NoSuch kind="site" id={id} />
  const country = b?.country
  const ths = (b?.theatres || mb?.theatres || row?.in || []).map(t => ({
    id: t,
    name: short(brief.theatres.find(x => x.id === t)?.name || t),
  }))
  const state = b?.state || mb?.state || ''
  const chips = (
    <span className="flex flex-wrap items-center gap-2">
      {state && !unwatched && <Tag mark={baseMark(state)}>{baseWord(state, b?.mainPart || mb?.part)}</Tag>}
      {(b?.type || mb?.kind) && <Tag>{KIND[b?.type || mb?.kind || ''] || b?.type || mb?.kind}</Tag>}
      {country && (
        <Lnk
          to={{ v: 'country', id: country.id }}
          go={go}
          className="inline-flex min-h-6 items-center rounded-full border border-line2 px-2 text-2xs text-fg2 hover:text-fg max-[899px]:min-h-11 max-[899px]:min-w-11 max-[899px]:justify-center"
        >
          {country.name}
        </Lnk>
      )}
      {ths.map(t => (
        <Lnk
          key={t.id}
          to={{ v: 'theatre', id: t.id }}
          go={go}
          className="inline-flex min-h-6 items-center rounded-full border border-line2 px-2 text-2xs text-fg2 hover:text-fg max-[899px]:min-h-11 max-[899px]:min-w-11 max-[899px]:justify-center"
        >
          {t.name}
        </Lnk>
      ))}
    </span>
  )
  const head = (
    <PlaceHead
      kind="site"
      where={country?.name || thName || undefined}
      name={name}
      state="none"
      members={chips}
      phone={phone}
      headRef={headRef}
    />
  )
  const lead = unwatched
    ? `${name}: no run watches it on radar yet.`
    : b?.lead || (b?.why ? whyText(b.why) : mb?.why ? whyText(mb.why) : undefined)
  const shellState = unwatched ? 'ready' : q.isPending && !mb ? 'loading' : q.isError && !mb ? 'failed' : 'ready'
  /* the phone's page ends with the next site of the same theatre, changed first (proposal 21) */
  const peers =
    live && th
      ? live.bases
          .filter(x => x.theatres.includes(th))
          .sort((x, y) => rankBase(y) - rankBase(x) || x.name.localeCompare(y.name))
      : []
  const next = peers.length > 1 ? peers[(peers.findIndex(x => x.id === id) + 1) % peers.length] : undefined
  return (
    <PlaceShell
      kind="site"
      tid={`site-${id}`}
      aside={unwatched ? undefined : <FollowButton id={followKey('s', id)} name={name} />}
      crumbs={crumbs}
      back={back}
      go={go}
      head={head}
      lead={lead}
      name={name}
      tabs={SITE_TABS}
      tab={tab}
      onTab={setTab}
      state={shellState}
      error={q.error}
      retry={() => q.refetch()}
      phone={phone}
    >
      {unwatched ? (
        <div className="px-5 py-4 max-[899px]:px-4">
          <Absent why="not-watched" detail={{ what: 'The radar count', source: 'the Sentinel-1 site watch', name }} />
          {row?.ll && <p className="mt-3 text-2xs text-fg3">Coordinates {coords(row.ll)}</p>}
        </div>
      ) : tab === 'history' ? (
        <SiteHistory b={b} mb={mb} />
      ) : b ? (
        <SiteOverview b={b} mb={mb} th={th} thName={thName} go={go} phone={phone} next={next} />
      ) : mb ? (
        <SiteLite b={mb} />
      ) : null}
    </PlaceShell>
  )
}

/* History: each part's count on every pass against its usual range, and the whole-site radar reading on each pass */
function SiteHistory({ b, mb }: { b?: BaseFile; mb?: MapBase }) {
  const parts = (b?.parts || []).filter(p => p.history.length > 1)
  const radar = b?.radar || mb?.radar || []
  if (!parts.length && radar.length < 2)
    return (
      <div className="px-5 py-4 max-[899px]:px-4">
        <p className="text-sm text-fg2">No radar pass is on record here yet.</p>
      </div>
    )
  return (
    <div className="grid gap-3 px-5 py-3 max-[899px]:px-4 @[720px]:grid-cols-2">
      {parts.map(p => (
        <PassTile key={p.part} p={p} hot={baseMark(p.state)} />
      ))}
      {radar.length > 1 && (
        <Tile title="Radar on each pass" aside="band is the usual range">
          <Spark
            v={radar}
            w="fill"
            h={60}
            variant="line"
            band={[-1, 1]}
            dot={baseMark(b?.state || mb?.state || '') || 'var(--fg)'}
            label={`Radar reading against this site's usual on the last ${radar.length} passes; latest ${radar[radar.length - 1]?.toFixed(1)} standard deviations`}
          />
        </Tile>
      )}
    </div>
  )
}

/* a site whose own file is missing: what the map knows */
function SiteLite({ b }: { b: MapBase }) {
  return (
    <div className="grid grid-cols-2 gap-3 px-5 py-3 max-[899px]:grid-cols-1 max-[899px]:px-4">
      {b.thumb ? (
        <div className="aspect-square overflow-hidden rounded-r2 bg-black">
          <img
            loading="lazy"
            decoding="async"
            src={asset(b.thumb)}
            alt={`Latest radar image of ${b.name}`}
            className="block h-full w-full object-cover"
          />
        </div>
      ) : (
        <span />
      )}
      {b.radar.length > 1 && (
        <Tile title="Radar on each pass" aside="band is the usual range">
          <Spark
            v={b.radar}
            w="fill"
            h={60}
            variant="line"
            band={[-1, 1]}
            dot={baseMark(b.state) || 'var(--fg)'}
            label={`Radar reading against this site's usual on the last ${b.radar.length} passes; latest ${b.radar[b.radar.length - 1]?.toFixed(1)} standard deviations`}
          />
        </Tile>
      )}
    </div>
  )
}

function SiteOverview({
  b,
  mb,
  th,
  thName,
  go,
  phone,
  next,
}: {
  b: BaseFile
  mb?: MapBase
  th?: string
  thName: string | null
  go: Go
  phone: boolean
  next?: MapBase
}) {
  const main = Math.max(
    0,
    b.parts.findIndex(p => p.part === b.mainPart),
  )
  const [sel, setSel] = useState(main)
  const [optical, setOptical] = useState(false)
  const p: BasePart | undefined = b.parts[sel]
  const radarPair: [Pic, Pic] | null = p?.images.marked
    ? [p.images.before, p.images.marked]
    : b.images.radar
      ? [b.images.radarBefore, b.images.radar]
      : null
  const optPair: [Pic, Pic] | null = b.images.optical ? [b.images.opticalBefore, b.images.optical] : null
  const showOpt = (optical && !!optPair) || (!radarPair && !!optPair)
  const pair = showOpt ? optPair : radarPair
  const hot = baseMark(p?.state || b.state)
  const caveat = (
    <p className="mt-1 shrink-0 text-2xs leading-normal text-fg3">
      A change on radar is a reason to look, not proof. Bright points are metal objects; shelters hide them.
      {p && !p.tested ? ' This count is not yet tested against past events.' : ''} Contains modified Copernicus Sentinel
      data.
    </p>
  )
  const parts = b.parts.length > 1 && (
    <ul aria-label="Parts of the site" className="mt-2 shrink-0 rounded-r2 border border-line px-3 py-1">
      {b.parts.map((q, i) => {
        const m = baseMark(q.state)
        return (
          <li key={q.part}>
            <button
              aria-pressed={i === sel}
              onClick={() => {
                setSel(i)
                setOptical(false)
              }}
              className={`flex w-full flex-wrap items-baseline justify-between gap-x-3 rounded-r1 py-1 text-left text-2xs ${i === sel ? 'text-fg' : 'text-fg2 hover:text-fg'}`}
            >
              {/* the state goes under a long part name instead of squeezing it to a word a line */}
              <span>
                <b className={i === sel ? 'font-medium' : 'font-normal'}>{PART_TITLE[q.part] || q.what}</b>{' '}
                <span className="text-fg3">{q.where}</span>
              </span>
              <span className="ml-auto flex shrink-0 items-center gap-2">
                {m && <i aria-hidden className="h-1.5 w-1.5 rounded-full" style={{ background: m }} />}
                {baseWord(q.state, q.part)}
                {q.now != null && q.usual != null ? (
                  <span className="num text-fg3">
                    {' '}
                    · {Math.round(q.now)} of {Math.round(q.usual)}
                  </span>
                ) : null}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
  const picture = (
    <div className="flex min-h-0 min-w-0 flex-col">
      <div className="mb-1 flex shrink-0 items-center justify-between gap-2">
        {radarPair && optPair ? (
          <Tabs
            variant="seg"
            size="sm"
            label="Kind of image"
            value={showOpt ? 'opt' : 'radar'}
            onChange={k => setOptical(k === 'opt')}
            tabs={[
              ['radar', 'Radar'],
              ['opt', 'Optical'],
            ]}
          />
        ) : (
          <span />
        )}
        <span className="min-w-0 text-right text-2xs text-fg3">
          {!showOpt && p ? (
            <>
              {PART_TITLE[p.part] || p.what} {p.where} ·{' '}
            </>
          ) : null}
          drag to compare
        </span>
      </div>
      {pair ? (
        <Compare
          before={pair[0]}
          after={pair[1]}
          what={showOpt ? 'Sentinel-2 optical image' : 'Sentinel-1 radar image'}
          name={b.name.split(',')[0]}
          className={`min-h-0 ${phone ? '[&>img:first-child]:aspect-[16/10]' : '[&>img:first-child]:aspect-square'} [&>img:first-child]:object-cover`}
          fitHeight={!phone}
        />
      ) : mb?.thumb ? (
        <div className="overflow-hidden rounded-r2 bg-black">
          <img
            loading="lazy"
            decoding="async"
            src={asset(mb.thumb)}
            alt={`Latest radar image of ${b.name}`}
            className={`block ${phone ? 'aspect-[16/10]' : 'aspect-square'} w-full object-cover`}
          />
        </div>
      ) : (
        <p className="text-xs text-fg3">No image of this site yet. Images arrive with the next imagery run.</p>
      )}
      {!phone && parts}
      {!phone && caveat}
    </div>
  )
  const pass = p ? (
    <PassTile p={p} hot={hot} />
  ) : (
    b.radar.length > 1 && (
      <Tile title="Radar on each pass" aside="band is the usual range">
        <Spark
          v={b.radar}
          w="fill"
          h={60}
          variant="line"
          band={[-1, 1]}
          dot={baseMark(b.state) || 'var(--fg)'}
          label={`Radar reading against this site's usual on the last ${b.radar.length} passes; latest ${b.radar[b.radar.length - 1]?.toFixed(1)} standard deviations`}
        />
      </Tile>
    )
  )
  const why = (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-3">
      {(b.about || b.note) && (
        <Tile title="Why it is watched">
          <p className="text-xs leading-normal text-fg2">{b.about || plainDates(b.note!)}</p>
        </Tile>
      )}
      <div className="grid gap-2">
        {th && thName && (
          <Lnk
            to={{ v: 'theatre', id: th, tab: 'ground' }}
            go={go}
            className="grid h-9 pointer-coarse:h-11 place-items-center rounded-r2 bg-sel text-xs font-medium text-selink"
          >
            Open {thName}
          </Lnk>
        )}
        <a
          href={`https://browser.dataspace.copernicus.eu/?zoom=14&lat=${b.ll[1]}&lng=${b.ll[0]}`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex h-9 pointer-coarse:h-11 items-center justify-center gap-2 rounded-r2 border border-line text-xs text-fg2 hover:bg-s2"
        >
          Copernicus Browser <ExternalLink size={12} aria-hidden />
        </a>
      </div>
      {phone && caveat}
      <p className="mt-auto text-2xs text-fg3">Coordinates {coords(b.ll)}</p>
    </div>
  )
  /* what radar shows, in the pipeline's words (the head used to carry it; the lead now opens the dossier) */
  const shows = b.why ? (
    <Tile title="What radar shows">
      <p className="text-xs leading-normal text-fg2">{whyText(b.why)}</p>
    </Tile>
  ) : null
  /* the bases tripwire at this site, with its own record (KESTREL_SPEC.md 8.5) */
  const wire = (
    <Tile title="Tripwire">
      <TripwirePanel rows={b.tripwires || []} scope="site" />
    </Tile>
  )
  const side = (
    <div className="flex min-h-0 min-w-0 flex-col gap-3">
      {shows}
      {pass}
      {wire}
      {why}
    </div>
  )
  /* the phone: one page, the picture full width, then the count, the parts, why it is watched and the way on (proposal 21) */
  if (phone)
    return (
      <div className="pb-4 pt-3">
        <div className="grid gap-3 px-4 @min-[600px]:grid-cols-2 @min-[600px]:items-start">
          {shows}
          {picture}
          {pass}
          {parts}
          {wire}
          {why}
          {next && (
            <Door
              to={{ v: 'site', id: next.id }}
              go={go}
              label={next.name.split(',')[0]}
              sub={`Next site in ${thName || 'this theatre'} · ${baseWord(next.state, next.part)}`}
              className="!mt-1 @min-[600px]:col-span-2"
            />
          )}
        </div>
      </div>
    )
  return (
    <div className="grid grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)] gap-3 px-5 pb-3 pt-3">
      {picture}
      {side}
    </div>
  )
}

/* the count on each pass drawn against its usual range, with the latest, the usual and the range */
