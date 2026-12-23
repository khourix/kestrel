/* Name and value in two columns, and what stands in the second: a place in the app, or a page outside it. Pages in World's panel say with it
   where a thing is and where it was read. */
import type { ReactNode } from 'react'
import { ExternalLink } from 'lucide-react'
import type { LonLat, Route } from '../data/data'
import { Lnk } from '../components/ui'
import { Card } from './page'

export type Rows = (readonly [string, ReactNode] | false | null | undefined | '')[]
export function RowsCard({ id = 'from', title, rows }: { id?: string; title: string; rows: Rows }) {
  return (
    <Card id={id} title={title}>
      <dl className="grid gap-2 text-xs">
        {rows
          .filter(r => !!r)
          .map(([k, v]) => (
            <div key={k} className="grid grid-cols-[84px_minmax(0,1fr)] gap-3">
              <dt className="text-fg3">{k}</dt>
              <dd className="min-w-0 text-fg [overflow-wrap:anywhere]">{v}</dd>
            </div>
          ))}
      </dl>
    </Card>
  )
}

const LINE = 'tap underline decoration-line2 underline-offset-4 hover:decoration-fg3'
export const Inside = ({ to, go, children }: { to: Route; go: (r: Route) => void; children: ReactNode }) => (
  <Lnk to={to} go={go} className={LINE}>
    {children}
  </Lnk>
)
export const Outside = ({ href, children, say }: { href: string; children: ReactNode; say?: string }) => (
  <a href={href} target="_blank" rel="noreferrer" className={LINE}>
    {children}
    <ExternalLink size={11} className="ml-1 inline text-fg3" aria-hidden />
    {say && <span className="sr-only"> ({say})</span>}
  </a>
)

/* "25.310° N, 56.530° E", or with fewer places where the point is only near */
export function degrees([lon, lat]: LonLat, places = 3) {
  const side = (x: number, up: string, down: string) => `${Math.abs(x).toFixed(places)}° ${x < 0 ? down : up}`
  return `${side(lat, 'N', 'S')}, ${side(lon, 'E', 'W')}`
}
