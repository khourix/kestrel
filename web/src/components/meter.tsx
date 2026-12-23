import type { ReactNode } from 'react'

/* a figure and the small bar before it, on a row's right edge */
export const Meter = ({ share, fill, children }: { share: number; fill: string; children: ReactNode }) => (
  <>
    <span className="h-1 overflow-hidden rounded-full bg-z0">
      <i className={`block h-full rounded-full ${fill}`} style={{ width: `${Math.min(100, share * 100)}%` }} />
    </span>
    <span className="num text-right text-xs text-fg2">{children}</span>
  </>
)
export const DANGER_FULL = 0.3 /* the chance that fills a danger bar: few countries are ever above it */
