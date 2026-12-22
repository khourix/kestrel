/* Where a page was opened from. Back (the arrow over a place, and Escape) returns there and says so: a country opened from
   "critical countries" goes back to that list with its filters, its order and its scroll as they were, not to World. The step
   before is the browser's own, so the arrow, Escape, the browser's Back and the phone's back gesture all do the same. A page
   opened by a link or typed in has no such step, and Back goes up one level instead (routes.tsx, back).

   The word travels in the history step itself (history.state.from), so it lasts through a reload. history.state also keeps top,
   how far the page was scrolled when it was left. */
import { NAME } from '../data/brand'

/* the page's own title is its name: "Iran, Ground · Kestrel" is "Iran, Ground", and World is titled with the app's name alone */
export const titleWord = (title: string) => (title === NAME ? 'World' : title.replace(` · ${NAME}`, ''))
export function cameFrom(): string | null {
  const s = history.state as { from?: unknown } | null
  return typeof s?.from === 'string' && s.from ? s.from : null
}
export function goBack(up: () => void) {
  if (cameFrom()) history.back()
  else up()
}

/* ---------------------------------------------------------------- scroll, kept per step */
/* the pane that scrolls the page: the phone's column, or the list a wide page marks with data-keep-scroll */
const pane = () =>
  document.querySelector<HTMLElement>('main [data-keep-scroll]') ??
  document.querySelector<HTMLElement>('[data-phone-scroll]')
export const scrollTop = () => Math.round(pane()?.scrollTop ?? 0)
/* the page may still be drawing its rows: it is tried again for up to a second, and given up as soon as the reader scrolls */
export function restoreScroll(top: number) {
  if (!top) return
  const end = performance.now() + 1000
  let stop = false
  const off = () => (stop = true)
  const events = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  events.forEach(e => addEventListener(e, off, { once: true, passive: true }))
  const step = () => {
    const p = pane()
    if (p && p.scrollHeight - p.clientHeight >= top) p.scrollTop = top
    if (!stop && performance.now() < end && Math.abs((p?.scrollTop ?? 0) - top) > 1) requestAnimationFrame(step)
    else events.forEach(e => removeEventListener(e, off))
  }
  requestAnimationFrame(step)
}
