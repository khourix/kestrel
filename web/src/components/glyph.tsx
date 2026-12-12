import { Activity, Waves, Wind, Flame, Mountain, Sun, Biohazard, WifiOff, TriangleAlert } from 'lucide-react'

/* Official alerts by kind (December 2026): one glyph per hazard, told apart by shape and word, never by colour (the colours
   stay for levels that passed their gates). The country pages and the map's peek card draw the Lucide icons; the map draws
   the same shapes from PATHS onto a canvas, as SDF icons that take the theme's ink. Shapes from Lucide (ISC licence). */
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

/* the same icons as SVG path data on Lucide's 24-unit grid (circles written as two arcs) */
const PATHS: Record<string, string[]> = {
  earthquake: [
    'M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2',
  ],
  flood: ['M2 12q2.5 2 5 0t5 0 5 0 5 0', 'M2 19q2.5 2 5 0t5 0 5 0 5 0', 'M2 5q2.5 2 5 0t5 0 5 0 5 0'],
  'tropical cyclone': ['M12.8 19.6A2 2 0 1 0 14 16H2', 'M17.5 8a2.5 2.5 0 1 1 2 4H2', 'M9.8 4.4A2 2 0 1 1 11 8H2'],
  wildfire: ['M12 3q1 4 4 6.5t3 5.5a1 1 0 0 1-14 0 5 5 0 0 1 1-3 1 1 0 0 0 5 0c0-2-1.5-3-1.5-5q0-2 2.5-4'],
  volcano: ['m8 3 4 8 5-5 5 15H2L8 3z'],
  drought: [
    'M16 12a4 4 0 1 1-8 0a4 4 0 1 1 8 0',
    'M12 2v2',
    'M12 20v2',
    'm4.93 4.93 1.41 1.41',
    'm17.66 17.66 1.41 1.41',
    'M2 12h2',
    'M20 12h2',
    'm6.34 17.66-1.41 1.41',
    'm19.07 4.93-1.41 1.41',
  ],
  outbreak: [
    'M14 11.9a2 2 0 1 1-4 0a2 2 0 1 1 4 0',
    'M6.7 3.4c-.9 2.5 0 5.2 2.2 6.7C6.5 9 3.7 9.6 2 11.6',
    'm8.9 10.1 1.4.8',
    'M17.3 3.4c.9 2.5 0 5.2-2.2 6.7 2.4-1.2 5.2-.6 6.9 1.5',
    'm15.1 10.1-1.4.8',
    'M16.7 20.8c-2.6-.4-4.6-2.6-4.7-5.3-.2 2.6-2.1 4.8-4.7 5.2',
    'M12 13.9v1.6',
    'M13.5 5.4c-1-.2-2-.2-3 0',
    'M17 16.4c.7-.7 1.2-1.6 1.5-2.5',
    'M5.5 13.9c.3.9.8 1.8 1.5 2.5',
  ],
  'internet outage': [
    'M12 20h.01',
    'M8.5 16.429a5 5 0 0 1 7 0',
    'M5 12.859a10 10 0 0 1 5.17-2.69',
    'M19 12.859a10 10 0 0 0-2.007-1.523',
    'M2 8.82a15 15 0 0 1 4.177-2.643',
    'M22 8.82a15 15 0 0 0-11.288-3.764',
    'm2 2 20 20',
  ],
  other: ['m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3', 'M12 9v4', 'M12 17h.01'],
}
/* the map icon's name for a kind */
export const glyphName = (kind: string) => 'g-' + (kind in PATHS ? kind : 'other').replace(/ /g, '-')
/* every map icon: [name, draw onto a square canvas of side s] */
export const GLYPH_ICONS: [string, (c: CanvasRenderingContext2D, s: number) => void][] = Object.entries(PATHS).map(
  ([kind, ds]) => [
    glyphName(kind),
    (c, s) => {
      const pad = s * 0.1,
        k = (s - 2 * pad) / 24
      c.save()
      c.translate(pad, pad)
      c.scale(k, k)
      c.lineWidth = 2.4
      c.lineCap = 'round'
      c.lineJoin = 'round'
      for (const d of ds) c.stroke(new Path2D(d))
      c.restore()
    },
  ],
)
