/* A count that rolls to its new value, each digit by the shortest way, when the day on show or the data changes (NumberFlow,
   number-flow.barvian.me). It never rolls as it first appears: a view arrives in its final shape. The digits that move are a picture;
   the number itself is text beside them, for a screen reader, a search in the page and a check. */
import { useLayoutEffect, useState } from 'react'
import NumberFlow from '@number-flow/react'
import { EASE_CSS, EASE_X_CSS, MS } from '../app/motion'
import { usePrefs } from '../app/settings'

const ROLL = { duration: MS.travel, easing: EASE_X_CSS },
  FADE = { duration: MS.leave, easing: EASE_CSS }

/* from: where it rolls from when it is drawn anew in the place of the same count (another element around it, say) */
export function Count({ n, from, className = '' }: { n: number; from?: number | null; className?: string }) {
  const [drawn, setDrawn] = useState(from ?? n)
  useLayoutEffect(() => setDrawn(n), [n])
  /* NumberFlow reads the device's own setting; the app's is given to it here */
  const still = usePrefs().prefs.motion === 'reduced'
  return (
    <span className={className}>
      <span className="sr-only">{n.toLocaleString('en-US')}</span>
      <NumberFlow
        aria-hidden
        value={drawn}
        locales="en-US"
        animated={!still}
        transformTiming={ROLL}
        spinTiming={ROLL}
        opacityTiming={FADE}
        className="ww-count"
      />
    </span>
  )
}
