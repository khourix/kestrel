/* The sea lane dossier (KESTREL_SPEC.md 8.6, K8): the head (SEA LANE, the name, its theatres as chips), the lead, then its shores
   with their Now and level, its tripwires, its signals and the incidents of the last 90 days. The map beside it fits the lane's
   shape and draws it (MapView, layer 6). A lane has no reading and no level (section 18): the head says so once, where a level
   would be. */
import { levelWord, shortDate, useLane, usePlaces, type LaneFile, type LaneSignal, type Route } from '../data/data'
import { Lnk, NowMark } from '../components/ui'
import { NotFound } from '../pages/notfound'
import { PlaceHead, PlaceShell, useHeadFocus } from './shell'
import { Absent, ChangeList, FollowButton, Part, TripwirePanel } from './parts'
import { followKey } from '../app/follow'

type Go = (r: Route, replace?: boolean) => void
const TABS = [['now', 'Overview']] as const
const chip =
  'inline-flex min-h-6 items-center gap-2 rounded-full border border-line2 px-2 text-2xs text-fg2 hover:text-fg max-[899px]:min-h-11 max-[899px]:min-w-11 max-[899px]:justify-center'

export function LaneDossier({ id, go, phone = false }: { id: string; go: Go; phone?: boolean }) {
  const q = useLane(id)
  const places = usePlaces()
  const headRef = useHeadFocus('lane/' + id)
  const row = places.data?.places.find(p => p.k === 'l' && p.id === id)
  const l = q.data
  const missing = q.isError && /HTTP 404/.test(String(q.error))
  if (missing && !row && !places.isPending) return <NotFound kind="lane" id={id} go={go} phone={phone} />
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
        <span className="flex flex-wrap items-center gap-2">
          <span className="text-2xs text-fg3" data-lane-reading>
            Sea lanes have no reading yet.
          </span>
          {theatres.map(t => (
            <Lnk key={t.id} to={{ v: 'theatre', id: t.id }} go={go} className={chip}>
              {t.name}
            </Lnk>
          ))}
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
  return (
    <div className="flex flex-col gap-5 px-5 py-4 max-[899px]:px-4">
      <Part title="Shores">
        {l.shores.length ? (
          <ul className="flex flex-wrap gap-2" aria-label={`${l.name}: its shores`}>
            {l.shores.map(s => (
              <li key={s.id}>
                <Lnk to={{ v: 'country', id: s.id }} go={go} className={chip}>
                  {s.name}
                  {s.now && <NowMark now={s.now} />}
                  {s.level && <span className="text-fg3">{levelWord(s.level)}</span>}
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
              <li key={i} className="flex items-baseline justify-between gap-3 border-t border-line py-2">
                <span className="min-w-0 truncate">{x.text}</span>
                <a
                  href={x.url}
                  target="_blank"
                  rel="noreferrer"
                  className="lnk inline-flex min-h-6 shrink-0 items-center text-2xs max-[899px]:min-h-11"
                >
                  {shortDate(x.day)}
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
    </div>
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
      className="flex items-baseline justify-between gap-3 border-t border-line py-2"
      data-signal={s.id}
      data-late={late || undefined}
    >
      <span className="min-w-0 truncate text-xs font-medium text-fg">{s.label}</span>
      <span className="flex shrink-0 items-baseline gap-2 text-2xs text-fg2">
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
