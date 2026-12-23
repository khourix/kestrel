/* A watched site's page in World's panel (docs/DESIGN.md, "The right panel"): before and after with a handle to drag, what changed and why
   the site is watched, the count on each pass for every part of it, its tripwire, and the places it belongs to. A site the list of places
   holds but no run watches opens too, and says so. The Satellite page keeps a peek of its own (pages/ground.tsx). */
import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  asset,
  shortDate,
  useSite,
  usePlaces,
  type BaseFile,
  type BasePart,
  type Brief,
  type LiveMap,
  type LonLat,
  type MapBase,
  type Pic,
  type Route,
} from '../data/data'
import { followKey } from '../app/follow'
import { useParam } from '../app/param'
import { ChartTable } from '../components/charttable'
import { PassChart } from '../components/passes'
import { Door, Spark, Tabs } from '../components/ui'
import { baseMark, baseWord, Compare, KIND, PART_TITLE, plainDates, sitePeers, whyText } from '../pages/ground'
import { NoSuch } from '../pages/notfound'
import { Card, CardNote, PageSection, PlacePage, useHeadFocus } from './page'
import { Absent, FollowButton } from './parts'
import { CountryRows, TheatreRows } from './placerows'
import { WiresCard } from './wires'

type Go = (r: Route, replace?: boolean) => void
/* the count on each pass has an address of its own (?tab=history) */
const SECTIONS = [
  ['now', 'Now'],
  ['history', 'Passes'],
] as const

export function SitePage({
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
  const q = useSite(id),
    b = q.data
  const places = usePlaces()
  const [tab, setTab] = useParam<'now' | 'history'>('tab', 'now', ['history'])
  const focus = useHeadFocus('site/' + id)
  const mb = live?.bases.find(x => x.id === id)
  const row = places.data?.places.find(p => p.k === 's' && p.id === id)
  const missing = q.isError && /HTTP 404/.test(String(q.error))
  if (missing && !mb && !row && !places.isPending) return <NoSuch kind="site" id={id} />
  /* listed, but with no file and no point on the map: no run watches it */
  const blind = missing && !mb && !!row
  const ths = b?.theatres ?? mb?.theatres ?? row?.in ?? [],
    known = [...brief.theatres, ...(brief.newer ?? [])]
  const name = (b?.name || mb?.name || row?.n || 'Site').split(',')[0]
  const state = b?.state ?? mb?.state ?? '',
    type = b?.type || mb?.kind || '',
    last = b?.last ?? mb?.last
  const peers = sitePeers(live, ths[0]),
    next = peers.length > 1 ? peers[(peers.findIndex(x => x.id === id) + 1) % peers.length] : undefined
  return (
    <PlacePage
      data="site"
      name={name}
      eyebrow={[KIND[type] || 'Site', b?.country?.name ?? b?.side ?? mb?.side].filter(Boolean).join(', ')}
      sub={
        blind
          ? 'Not watched from space yet'
          : state && (
              <span data-state-word={state}>
                <i
                  aria-hidden
                  className="mr-2 inline-block h-2 w-2 rotate-45"
                  style={{ background: baseMark(state) ?? 'var(--edge)' }}
                />
                {baseWord(state)}
                {last && `, last pass ${shortDate(last)}`}
              </span>
            )
      }
      sections={SECTIONS}
      section={tab}
      onSection={setTab}
      back={ths[0] ? { v: 'theatre', id: ths[0], tab: 'ground' } : { v: 'brief' }}
      go={go}
      phone={phone}
      aside={blind ? undefined : <FollowButton id={followKey('s', id)} name={name} />}
      state={blind ? 'ready' : q.isPending && !mb ? 'loading' : q.isError && !mb ? 'failed' : 'ready'}
      error={q.error}
      retry={() => q.refetch()}
      headRef={el => {
        focus.current = el
      }}
    >
      <PageSection k="now" label="Now">
        {blind ? (
          <Card id="blind">
            <Absent why="not-watched" detail={{ what: 'The radar count', source: 'the Sentinel-1 site watch', name }} />
          </Card>
        ) : b ? (
          <>
            <PictureCard b={b} mb={mb} />
            <WhyCard b={b} />
          </>
        ) : (
          mb && <Card id="picture">{mb.thumb ? <Thumb b={mb} /> : <NoPicture />}</Card>
        )}
      </PageSection>
      <PageSection k="history" label="Passes">
        {b?.parts.map((p, i) => (
          <PassCard key={p.part} p={p} first={!i} phone={phone} />
        ))}
        {!blind && !b?.parts.length && <RadarCard radar={b?.radar ?? mb?.radar ?? []} state={state} />}
      </PageSection>
      {b && <WiresCard rows={b.tripwires ?? []} />}
      {(ths.length > 0 || b?.country) && (
        <Card id="part-of" title={ths.length > 0 ? 'Watched for' : 'Country'}>
          {ths.length > 0 && (
            <TheatreRows rows={ths.map(t => ({ id: t, name: known.find(x => x.id === t)?.name ?? t }))} go={go} />
          )}
          {b?.country && (
            <div className={ths.length ? 'border-t border-line' : ''}>
              <CountryRows rows={[{ id: b.country.id, name: b.country.name, note: 'The country it is in' }]} go={go} />
            </div>
          )}
        </Card>
      )}
      <Where ll={b?.ll ?? mb?.ll ?? row?.ll} />
      {phone && next && (
        <Door to={{ v: 'site', id: next.id }} go={go} label={next.name.split(',')[0]} sub={baseWord(next.state)} />
      )}
    </PlacePage>
  )
}

/* ---------------------------------------------------------------- the picture */
const SHORT: Record<string, string> = { apron: 'Aircraft', harbour: 'Ships', ground: 'Vehicles' }
/* The two latest radar pictures of the part that is counted, or two photographs, the earlier over the later up to the handle. */
function PictureCard({ b, mb }: { b: BaseFile; mb?: MapBase }) {
  const drawn = b.parts.filter(p => p.images.marked)
  const [part, setPart] = useState(() => (drawn.some(p => p.part === b.mainPart) ? b.mainPart : drawn[0]?.part))
  const [kind, setKind] = useState<'radar' | 'photo'>('radar')
  const p = drawn.find(x => x.part === part)
  const radar: [Pic, Pic] | null = p
      ? [p.images.before, p.images.marked]
      : b.images.radar
        ? [b.images.radarBefore, b.images.radar]
        : null,
    photo: [Pic, Pic] | null = b.images.optical ? [b.images.opticalBefore, b.images.optical] : null
  const on = kind === 'photo' && photo ? 'photo' : radar ? 'radar' : 'photo',
    pair = on === 'photo' ? photo : radar
  if (!pair) return <Card id="picture">{mb?.thumb ? <Thumb b={mb} /> : <NoPicture />}</Card>
  return (
    <Card id="picture">
      <Compare
        key={on + part}
        before={pair[0]}
        after={pair[1]}
        what={on === 'photo' ? 'Sentinel-2 photograph' : 'Sentinel-1 radar picture'}
        name={b.name.split(',')[0]}
        className="[&>img:first-child]:aspect-square [&>img:first-child]:object-cover"
      />
      {(radar && photo) || (on === 'radar' && drawn.length > 1) ? (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          {radar && photo && (
            <Tabs
              variant="seg"
              size="sm"
              label="Kind of picture"
              value={on}
              onChange={setKind}
              tabs={[
                ['radar', 'Radar'],
                ['photo', 'Photo'],
              ]}
            />
          )}
          {on === 'radar' && drawn.length > 1 && (
            <Tabs
              variant="seg"
              size="sm"
              label="Part of the site"
              value={part!}
              onChange={setPart}
              tabs={drawn.map(x => [x.part, SHORT[x.part] ?? x.what] as const)}
            />
          )}
        </div>
      ) : null}
      <CardNote>
        {on === 'radar'
          ? 'On radar a bright point is a metal object; a shelter hides what is in it. A change is a reason to look, not proof.'
          : 'A photograph needs a clear sky, so it can be weeks older than the radar.'}{' '}
        Contains modified Copernicus Sentinel data.
      </CardNote>
    </Card>
  )
}
const Thumb = ({ b }: { b: MapBase }) => (
  <img
    loading="lazy"
    decoding="async"
    src={asset(b.thumb!)}
    alt={`Latest radar picture of ${b.name}`}
    className="block aspect-square w-full rounded-r2 object-cover"
  />
)
const NoPicture = () => (
  <p className="text-xs text-fg2">No picture of this site yet. Pictures arrive with the next imagery run.</p>
)

/* what radar shows, in the pipeline's words, and why anyone looks there */
function WhyCard({ b }: { b: BaseFile }) {
  const say = b.why ? whyText(b.why) : b.lead,
    about = b.about || (b.note && plainDates(b.note))
  if (!say && !about) return null
  return (
    <Card id="why" title={baseMark(b.state) ? 'What changed' : 'What radar shows'}>
      {say && <p className="font-serif text-md leading-snug text-fg [text-wrap:pretty]">{say}</p>}
      {about && <p className={`text-xs leading-snug text-fg2 ${say ? 'mt-2' : ''}`}>{about}</p>}
    </Card>
  )
}

/* ---------------------------------------------------------------- the passes */
const n0 = (v: number | null) => (v == null ? '–' : `${Math.round(v)}`)
export function PassCard({ p, first, phone }: { p: BasePart; first: boolean; phone: boolean }) {
  const seen = p.history.filter(x => x[1] != null)
  return (
    <Card
      id={`passes-${p.part}`}
      title={PART_TITLE[p.part] || p.what}
      figure={p.low != null && p.high != null ? `usually ${n0(p.low)} to ${n0(p.high)}` : undefined}
    >
      {p.now != null && (
        <p className="mb-2 flex items-baseline gap-2">
          <b className="num text-xl font-medium leading-none tracking-tighter text-fg">{n0(p.now)}</b>
          <span className="text-2xs text-fg3">
            bright objects {p.where.replace(/ \(.*\)/, '')} on the latest pass{p.note && `, ${p.note}`}
          </span>
        </p>
      )}
      <PassChart p={p} />
      <CardNote>
        {first && 'Each dot is one satellite pass, on the range usual for its orbit. Orange lies outside that range. '}
        {!p.tested && 'This count is not yet tested on past events. '}
        {seen.length > 1 && (
          <ChartTable
            label={`${PART_TITLE[p.part] || p.what} on each pass`}
            head={['Pass', 'Counted', 'Usual', 'Usual range']}
            rows={[...p.history]
              .reverse()
              .map(([d, v, u, lo, hi]) => [
                d,
                v,
                u == null ? null : Math.round(u),
                lo == null || hi == null ? null : `${n0(lo)} to ${n0(hi)}`,
              ])}
            phone={phone}
            flat
          />
        )}
      </CardNote>
    </Card>
  )
}
/* a site whose parts are not counted yet: how its whole radar picture compares */
function RadarCard({ radar, state }: { radar: number[]; state: string }) {
  return (
    <Card id="passes" title="Radar on each pass" figure={radar.length > 1 ? `${radar.length} passes` : undefined}>
      {radar.length > 1 ? (
        <>
          <Spark
            v={radar}
            w="fill"
            h={60}
            variant="line"
            band={[-1, 1]}
            dot={baseMark(state) || 'var(--fg)'}
            label={`Radar against this site's usual on the last ${radar.length} passes; latest ${radar[radar.length - 1]?.toFixed(1)} standard deviations`}
          />
          <CardNote>The band is its usual range. Its parts are not counted one by one yet.</CardNote>
        </>
      ) : (
        <p className="text-xs text-fg2">No radar pass is on record here yet.</p>
      )}
    </Card>
  )
}

/* ---------------------------------------------------------------- where */
function Where({ ll }: { ll?: LonLat }) {
  if (!ll) return null
  const side = (x: number, up: string, down: string) => `${Math.abs(x).toFixed(3)}° ${x < 0 ? down : up}`
  return (
    <Card id="where" title="Where it is">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-fg2">
        <span className="num">
          {side(ll[1], 'N', 'S')}, {side(ll[0], 'E', 'W')}
        </span>
        <a
          href={`https://browser.dataspace.copernicus.eu/?zoom=14&lat=${ll[1]}&lng=${ll[0]}`}
          target="_blank"
          rel="noreferrer"
          className="lnk inline-flex min-h-6 items-center gap-2 pointer-coarse:min-h-11"
        >
          Open in Copernicus Browser <ExternalLink size={12} aria-hidden />
        </a>
      </div>
    </Card>
  )
}
