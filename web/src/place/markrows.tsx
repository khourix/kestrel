/* Marks of one kind as rows, each opening its own page: what it is, one line about it, and how far it is from the one that is open. The
   pages of single marks, the lists and a sea lane's page draw theirs with it. */
import type { ReactNode } from 'react'
import { Ship } from 'lucide-react'
import type { Route } from '../data/data'
import { KM_PER_MILE, markLine, markName, type Mark } from '../data/marks'
import { fmtDist, type Prefs } from '../app/settings'
import { Lnk } from '../components/ui'
import { Fold } from './page'

type Go = (r: Route) => void
export const MARK_ROW =
  'group -mx-2 grid min-h-8 items-start gap-3 rounded-r2 px-2 py-1 text-xs transition-colors duration-hover hover:bg-s3 pointer-coarse:min-h-11 pointer-coarse:items-center'
/* "42 nm", or in metric "78 km"; two at the same spot are no distance apart */
export const apart = (miles: number, units: Prefs['units']) =>
  miles < 1 ? 'same place' : fmtDist(Math.round(miles), units)
/* the reach of a card, in full: "150 nautical miles", "280 km" */
export const reach = (miles: number, units: Prefs['units']) =>
  units === 'metric' ? `${Math.round((miles * KM_PER_MILE) / 10) * 10} km` : `${miles} nautical miles`

export type MarkRow = { m: Mark; end?: ReactNode; sub?: string }
export function MarkRows({
  rows,
  first = 8,
  all,
  go,
}: {
  rows: MarkRow[]
  /* how many stand before the button */
  first?: number
  /* the button that shows the rest: "All 24 reports" */
  all?: string
  go: Go
}) {
  const list = (xs: MarkRow[]) => (
    <ul data-mark-rows>
      {xs.map(({ m, end, sub = markLine(m) }) => (
        <li key={m.id} className="border-t border-line first:border-0">
          <Lnk
            to={{ v: 'mark', id: m.id }}
            go={go}
            className={`${MARK_ROW} ${m.kind === 'ship' ? 'grid-cols-[16px_minmax(0,1fr)_auto]' : 'grid-cols-[minmax(0,1fr)_auto]'}`}
          >
            {m.kind === 'ship' && <ShipSign attack={m.x.attack} />}
            <span className="min-w-0">
              <span className="block leading-5 text-fg">{markName(m)}</span>
              {sub && <span className="block text-2xs leading-snug text-fg3 group-hover:text-fg2">{sub}</span>}
            </span>
            {end != null && <span className="num whitespace-nowrap leading-5 text-fg3">{end}</span>}
          </Lnk>
        </li>
      ))}
    </ul>
  )
  return (
    <>
      {list(rows.slice(0, first))}
      {rows.length > first && (
        <Fold name="marks" closed={all ?? `All ${rows.length}`} open={`Show only the first ${first}`}>
          {() => <div className="mt-2 border-t border-line pt-1">{list(rows.slice(first))}</div>}
        </Fold>
      )}
    </>
  )
}
/* ivory for a ship attacked, grey for one that was only threatened, as on the globe */
export const ShipSign = ({ attack }: { attack: boolean }) => (
  <span aria-hidden className={`grid h-5 place-items-center ${attack ? 'text-happened' : 'text-fg3'}`}>
    <Ship size={14} strokeWidth={1.8} />
  </span>
)
