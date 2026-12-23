import { Activity, Waves, Wind, Flame, Mountain, Sun, Biohazard, WifiOff, TriangleAlert } from 'lucide-react'

/* Official alerts by kind (December 2026): one glyph per hazard, told apart by shape and word, never by colour (the colours
   stay for levels that passed their gates). The pages and the map's card draw the Lucide icons (ISC licence); on the map every alert
   is one shape, a triangle (map/marks.ts), and its card says which kind it is. */
export const KINDS = [
  'earthquake',
  'flood',
  'tropical cyclone',
  'wildfire',
  'volcano',
  'drought',
  'outbreak',
  'internet outage',
] as const

export function Glyph({
  kind,
  size = 15,
  className = 'shrink-0 text-fg2',
}: {
  kind: string
  size?: number
  className?: string
}) {
  const p = { size, 'aria-hidden': true, className } as const
  if (kind === 'earthquake') return <Activity {...p} />
  if (kind === 'flood') return <Waves {...p} />
  if (kind === 'tropical cyclone') return <Wind {...p} />
  if (kind === 'wildfire') return <Flame {...p} />
  if (kind === 'volcano') return <Mountain {...p} />
  if (kind === 'drought') return <Sun {...p} />
  if (kind === 'outbreak') return <Biohazard {...p} />
  if (kind === 'internet outage') return <WifiOff {...p} />
  return <TriangleAlert {...p} />
}
