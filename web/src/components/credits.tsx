/* Who made the map's data, where the map's own credit line is out of reach: a full briefing lies over the whole globe. */
import { Fragment, useState } from 'react'
import { Info } from 'lucide-react'

const MADE_BY = [
  ['OpenStreetMap', 'https://openstreetmap.org/copyright'],
  ['Protomaps', 'https://protomaps.com'],
  ['Natural Earth', 'https://www.naturalearthdata.com'],
  ['NASA', 'https://science.nasa.gov/earth/earth-observatory/'],
  ['GEBCO', 'https://www.gebco.net'],
]
export function MapCredits({ className = '' }: { className?: string }) {
  const [on, setOn] = useState(false)
  return (
    <span
      className={`flex h-6 items-center rounded-full bg-[color-mix(in_oklab,var(--s1)_88%,transparent)] text-2xs text-fg2 ${className}`}
    >
      {on && (
        <span className="pl-3">
          {MADE_BY.map(([name, href], i) => (
            <Fragment key={name}>
              {i > 0 && ', '}
              <a href={href} target="_blank" rel="noreferrer" className="tap lnk">
                {name}
              </a>
            </Fragment>
          ))}
        </span>
      )}
      <button
        type="button"
        onClick={() => setOn(!on)}
        aria-expanded={on}
        aria-label="Map credits"
        className="tap grid h-6 w-6 place-items-center rounded-full"
      >
        <Info size={14} aria-hidden />
      </button>
    </span>
  )
}
