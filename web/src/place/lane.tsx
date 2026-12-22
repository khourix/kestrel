/* The sea lane dossier (KESTREL_SPEC.md 8.6, K8): the head (SEA LANE, the name, the theatres it is watched for), the lead, then its shores
   with their Now and level, its tripwires, its signals and the incidents of the last 90 days. The map beside it fits the lane's
   shape and draws it (MapView, layer 6). A lane has no reading and no level (section 18): the head says so once, where a level
   would be. */
import { shortDate, useLane, usePlaces, type LaneFile, type LaneSignal, type Route } from '../data/data'
import { ExternalLink } from 'lucide-react'
import { LevelChip, Lnk, NowMark } from '../components/ui'
import { NoSuch } from '../pages/notfound'
import { PlaceHead, PlaceShell, useHeadFocus } from './shell'
import { Absent, ChangeList, FollowButton, Part, TripwirePanel, WatchedFor } from './parts'
import { followKey } from '../app/follow'

type Go = (r: Route, replace?: boolean) => void
const TABS = [['now', 'Overview']] as const

export function LaneDossier({ id, go, phone = false }: { id: string; go: Go; phone?: boolean }) {
  const q = useLane(id)
  const places = usePlaces()
  const headRef = useHeadFocus('lane/' + id)
  const row = places.data?.places.find(p => p.k === 'l' && p.id === id)
  const l = q.data
  const missing = q.isError && /HTTP 404/.test(String(q.error))
  if (missing && !row && !places.isPending) return <NoSuch kind="lane" id={id} />
  const name = l?.name || row?.n || 'Sea lane'
  const theatres = l?.theatres || []
  const back: Route = theatres[0] ? { v: 'theatre', id: theatres[0].id } : { v: 'places', q: { kind: 'lane' } }
  const crumbs: [string, Route?][] = [
    ['World', { v: 'brief' }],
    ['Sea lanes', { v: 'places', q: { kind: 'lane' } }],
    [name],
  ]
  const head = (
    <PlaceHead
      kind="lane"
      name={name}
      state="none"
      phone={phone}
      headRef={headRef}
      members={
        <span className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <span className="text-2xs text-fg3" data-lane-reading>
            Sea lanes are not scored yet.
          </span>
          <WatchedFor theatres={theatres} go={go} />
        </span>
      }
    />
  )
  return (
    <PlaceShell
      kind="lane"
      tid={`lane-${id}`}
      aside={<FollowButton id={followKey('l', id)} name={name} />}
      crumbs={crumbs}
      back={back}
      go={go}
      head={head}
      lead={l?.lead}
      name={name}
      tabs={TABS}
      tab="now"
      onTab={() => {}}
      state={missing ? 'notfound' : q.isPending ? 'loading' : q.isError ? 'failed' : 'ready'}
      error={q.error}
      retry={() => q.refetch()}
      phone={phone}
    >
      {l && <LaneOverview l={l} go={go} />}
    </PlaceShell>
  )
}

function LaneOverview({ l, go }: { l: LaneFile; go: Go }) {
  /* a family the lane's health marks late (or never read) shows no value as if current: the row says late, and the incident
     count and its empty state give way to the late note, so a stalled feed never reads as a calm lane (K5) */
  const fam = new Map((l.health?.families || []).map(f => [f.id, f]))
  const late = (id: string) => {
    const f = fam.get(id)
    return !!f && (f.late || !f.day)
  }
  const incLate = late('sea_incidents')
  const places = usePlaces().data?.places
  const chance = (id: string) => places?.find(p => p.k === 'c' && p.id === id)?.ch
  return (
    <>
      <Part title="Shores">
        {l.shores.length ? (
          <ul className="flex flex-wrap items-baseline gap-x-5 gap-y-2" aria-label={`${l.name}: its shores`}>
            {l.shores.map(s => (
              <li key={s.id}>
                <Lnk
                  to={{ v: 'country', id: s.id }}
                  go={go}
                  className="tap lnk inline-flex items-baseline gap-2 text-xs text-fg"
                >
                  {s.name}
                  {s.now && <NowMark now={s.now} word={false} />}
                  {s.level && <LevelChip level={s.level} chance={chance(s.id)} />}
                </Lnk>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-2xs text-fg2">No shore country is listed for this lane.</p>
        )}
      </Part>
      <Part title="Tripwires">
        <TripwirePanel rows={l.tripwires} scope="lane" />
      </Part>
      <Part title="Signals">
        {l.signals.length ? (
          <ul>
            {l.signals.map(s => (
              <LaneSignalRow key={s.id} s={s} late={late(s.id)} />
            ))}
          </ul>
        ) : (
          <Absent why="not-watched" />
        )}
      </Part>
      <Part title="Incidents, last 90 days" aside={<span className="text-2xs text-fg3">reported to UKMTO</span>}>
        {incLate ? (
          <Absent why="late" detail={{ source: 'UKMTO', date: fam.get('sea_incidents')?.day ?? undefined }} />
        ) : l.incidents.length ? (
          <ul className="text-xs text-fg2" data-lane-incidents>
            {l.incidents.map((x, i) => (
              <li key={i} className="border-t border-line">
                <a
                  href={x.url}
                  target="_blank"
                  rel="noreferrer"
                  className="group -mx-2 flex min-h-9 items-baseline justify-between gap-3 rounded-r1 px-2 py-2 hover:bg-s2 max-[899px]:min-h-11"
                >
                  <span className="min-w-0 leading-snug text-fg group-hover:underline group-hover:decoration-line2 group-hover:underline-offset-[3px]">
                    {x.text}
                  </span>
                  <span className="num shrink-0 text-2xs text-fg2">
                    {shortDate(x.day)}
                    <ExternalLink size={11} className="ml-1 inline text-fg3 group-hover:text-fg" aria-hidden />
                  </span>
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-2xs text-fg2">None reported in the lane in the last 90 days.</p>
        )}
      </Part>
      {l.changes && (
        <Part title="What changed here" aside="the last 7 days">
          <ChangeList changes={l.changes} from={l.changesFrom} />
        </Part>
      )}
    </>
  )
}

/* a lane signal: its newest value and, for transits, its share of the usual; a value missing says so, never a zero. A late one
   says late and keeps its day, with no share of the usual and no incident count, which would read as now */
function LaneSignalRow({ s, late }: { s: LaneSignal; late: boolean }) {
  const value =
    late && s.id === 'sea_incidents'
      ? 'No count'
      : s.latest == null
        ? 'No data'
        : s.id === 'sea_incidents'
          ? `${s.latest} in ${s.window ?? 30} days`
          : Math.round(s.latest).toLocaleString('en-GB')
  return (
    <li
      className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 border-t border-line py-2"
      data-signal={s.id}
      data-late={late || undefined}
    >
      <span className="min-w-0 text-xs font-medium text-fg">{s.label}</span>
      <span className="ml-auto flex flex-wrap items-baseline justify-end gap-x-2 text-2xs text-fg2">
        <span className="num text-sm font-semibold text-fg">{value}</span>
        {!late && s.usual_share != null && (
          <span>
            {Math.round(s.usual_share * 100)}% of usual
            {s.usual != null && ` (${s.usual} a day${s.usual_of ? ` in ${s.usual_of}` : ''})`}
          </span>
        )}
        {s.day && <span className="text-fg3">{shortDate(s.day)}</span>}
        {late && <span className="text-fg">late</span>}
      </span>
    </li>
  )
}
