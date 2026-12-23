/* Where a page was opened from. Back (the arrow over a place, and Escape) returns there and says so: a country opened from
   "critical countries" goes back to that list with its filters, its order and its scroll as they were, not to World. The step
   before is the browser's own, so the arrow, Escape, the browser's Back and the phone's back gesture all do the same. A page
   opened by a link or typed in has no such step, and Back goes up one level instead (routes.tsx, back).

   The word travels in the history step itself (history.state.from), so it lasts through a reload. history.state also keeps top,
   how far the page was scrolled when it was left. */
import { NAME } from '../data/brand'

/* the page's own title is its name: "Iran, Sites · Kestrel" is "Iran, Sites", and World is titled with the app's name alone */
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
/* the pane that scrolls the page: the phone's column, or the list a wide page marks with data-keep-scroll. World's panels keep theirs
   under a page that covers them, inert or behind it, so the last one that can be seen is the page's. */
const pane = () =>
  [...document.querySelectorAll<HTMLElement>('main [data-keep-scroll]')].findLast(
    x => x.offsetParent && !x.closest('[inert]'),
  ) ?? document.querySelector<HTMLElement>('[data-phone-scroll]')
export const scrollTop = () => Math.round(pane()?.scrollTop ?? 0)
/* the page may still be drawing its rows, or be a frame short while the one before it leaves: it is held there for a second, and let go
   as soon as the reader does anything */
export function restoreScroll(top: number) {
  if (!top) return
  const end = performance.now() + 1000
  let stop = false
  const off = () => (stop = true)
  const events = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  events.forEach(e => addEventListener(e, off, { once: true, passive: true }))
  const step = () => {
    const p = pane()
    if (!stop && p && p.scrollHeight - p.clientHeight >= top && Math.abs(p.scrollTop - top) > 1) p.scrollTop = top
    if (!stop && performance.now() < end) requestAnimationFrame(step)
    else events.forEach(e => removeEventListener(e, off))
  }
  requestAnimationFrame(step)
}

/* ---------------------------------------------------------------- focus, kept per step */
/* What was pressed to leave the page, as a selector: a row of a list, or a link by its address. Back puts the keyboard on it again,
   so a reader who walks a list with Tab goes on from the row they opened, not from the top of the page. */
export function focusKey(): string | null {
  const a = document.activeElement
  if (!a || a === document.body) return null
  for (const k of ['data-row', 'data-sid', 'data-focus']) {
    const row = a.closest(`[${k}]`)
    if (row) return `[${k}="${CSS.escape(row.getAttribute(k)!)}"]`
  }
  const href = a.closest('a[href]')?.getAttribute('href')
  return href ? `a[href="${CSS.escape(href)}"]` : null
}
/* the page may still be drawing its rows: it is tried again for up to a second, and given up when the reader does something else */
export function restoreFocus(key: unknown) {
  if (typeof key !== 'string' || !key) return
  try {
    document.querySelector(key)
  } catch {
    return // not a selector this version wrote
  }
  const end = performance.now() + 1000
  let stop = false
  const off = () => (stop = true)
  addEventListener('keydown', off, { once: true })
  addEventListener('pointerdown', off, { once: true })
  const step = () => {
    if (stop) return
    const el = [...document.querySelectorAll<HTMLElement>(key)].find(x => x.offsetParent && !x.closest('[inert]'))
    const to = el?.matches('a,button') ? el : el?.querySelector<HTMLElement>('a,button')
    if (to) {
      to.focus({ preventScroll: true })
      const r = to.getBoundingClientRect()
      if (r.bottom < 0 || r.top > innerHeight) to.scrollIntoView({ block: 'nearest' })
    } else if (performance.now() < end) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}
