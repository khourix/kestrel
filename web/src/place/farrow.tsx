import type { Ref } from 'react'
import { fmtZ, type Route } from '../data/data'
import { Lnk, Spark } from '../components/ui'
import { zMark, zWord } from '../pages/views'

/* A signal in a card's short list: its name, without the place the page has named, what kind it is, its line and how many standard
   deviations it is from its own usual. The line keeps its room while it is on its way. */
export function FarLine({
  to,
  name,
  sub,
  z,
  line,
  near,
  go,
}: {
  to: Route
  name: string
  sub: string
  z: number
  line?: (number | null)[]
  /* watched by a list that asks for the line only once it is near */
  near?: Ref<HTMLSpanElement>
  go: (r: Route) => void
}) {
  return (
    <Lnk
      to={to}
      go={go}
      className="group -mx-2 grid min-h-11 grid-cols-[minmax(0,1fr)_84px_36px] items-center gap-3 rounded-r2 px-2 py-2 transition-colors duration-hover hover:bg-s3"
    >
      <span className="min-w-0">
        <span className="block text-xs leading-snug text-fg [text-wrap:pretty]">{name}</span>
        <span className="block text-2xs leading-snug text-fg3">
          {sub}
          {z < 0 && ', calmer'}
        </span>
      </span>
      <span ref={near} className="block h-7">
        {line && line.length > 1 && <Spark v={line} w={84} h={28} variant="line" stroke="var(--fg3)" dot={zMark(z)} />}
      </span>
      <span className="num text-right text-xs text-fg" title={zWord(z)}>
        {fmtZ(z)}
      </span>
    </Lnk>
  )
}
