/* The places next to the one that is open, as rows that lead to them: the theatres it counts in, with their early warning, and countries,
   with their standing danger. The list of places (places.json) holds both, so nothing else is asked for. */
import {
  chanceWord,
  levelVar,
  short,
  theatreWord,
  usePlaces,
  warnChance,
  type PlaceRow,
  type Route,
} from '../data/data'
import { DANGER_FULL, Meter } from '../components/meter'
import { Lnk, NowMark } from '../components/ui'
import { Fold } from './page'

type Go = (r: Route) => void
export type Near = { id: string; name: string; note?: string }
const ROW =
  '-mx-2 grid min-h-9 items-center gap-3 rounded-r2 px-2 py-1 transition-colors duration-hover hover:bg-s3 pointer-coarse:min-h-11'
const find = (places: PlaceRow[] | undefined, k: PlaceRow['k'], id: string) =>
  places?.find(p => p.k === k && p.id === id)

export function TheatreRows({ rows, go }: { rows: Near[]; go: Go }) {
  const places = usePlaces().data?.places
  return (
    <ul>
      {rows.map(r => {
        const p = find(places, 't', r.id),
          chance = warnChance(p?.wn)
        return (
          <li key={r.id} data-near={r.id} className="border-t border-line first:border-0">
            <Lnk to={{ v: 'theatre', id: r.id }} go={go} className={`${ROW} grid-cols-[minmax(0,1fr)_auto]`}>
              <Name name={short(r.name)} note={r.note} now={p?.now} />
              {p && (
                <span className="whitespace-nowrap text-right text-xs text-fg2">
                  <span style={{ color: levelVar(p.lv, 'var(--fg2)') }}>
                    {theatreWord({ level: p.lv ?? null, levelFrom: p.wn ? 'warning' : undefined })}
                  </span>
                  {chance && <span className="num ml-2">{chance}</span>}
                </span>
              )}
            </Lnk>
          </li>
        )
      })}
    </ul>
  )
}

/* first: how many stand before the button */
export function CountryRows({ rows, first = 6, go }: { rows: Near[]; first?: number; go: Go }) {
  const places = usePlaces().data?.places
  const list = (xs: Near[]) => (
    <ul>
      {xs.map(r => {
        const p = find(places, 'c', r.id)
        return (
          <li key={r.id} data-near={r.id} className="border-t border-line first:border-0">
            <Lnk to={{ v: 'country', id: r.id }} go={go} className={`${ROW} grid-cols-[minmax(0,1fr)_64px_36px]`}>
              <Name name={r.name} note={r.note} now={p?.now} />
              {p?.ch == null ? (
                <span className="col-span-2 text-right text-2xs text-fg3">{p ? 'not measured' : ''}</span>
              ) : (
                <Meter share={p.ch / DANGER_FULL} fill="bg-risk">
                  {chanceWord(p.ch)}
                </Meter>
              )}
            </Lnk>
          </li>
        )
      })}
    </ul>
  )
  return (
    <>
      {list(rows.slice(0, first))}
      {rows.length > first && (
        <Fold name="countries" closed={`All ${rows.length} countries`} open={`Show only the first ${first}`}>
          {() => <div className="border-t border-line">{list(rows.slice(first))}</div>}
        </Fold>
      )}
    </>
  )
}

const Name = ({ name, note, now }: Omit<Near, 'id'> & { now?: PlaceRow['now'] }) => (
  <span className="min-w-0 text-xs leading-snug text-fg">
    {name}
    {(note || now) && (
      <span className="flex flex-wrap items-baseline gap-x-2 text-2xs text-fg3">
        {note}
        {now && <NowMark now={now} />}
      </span>
    )}
  </span>
)
