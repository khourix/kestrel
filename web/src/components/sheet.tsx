/* The phone's sheet: one surface over the globe that holds the list or the open page (docs/DESIGN.md, "On a phone"). It rests at three
   heights (app/panels.ts), follows the finger on its handle, and settles in the direction of the pull. At its lowest there is too little
   of it to scroll, so there the whole sheet is its handle. */
import { useLayoutEffect, useRef, type PointerEvent, type ReactNode } from 'react'
import { PEEK, peekOf, settle, sheetTop, tapped, type Rest } from '../app/panels'

const MOVED = 6 /* px a finger may stray in a tap */
const GIVE = 12 /* px the sheet follows a finger past its highest and its lowest */

export function Sheet({
  at,
  onRest,
  h,
  peek,
  onPeek,
  full = false,
  children,
}: {
  at: Rest
  onRest: (r: Rest) => void
  /* px between the top of the screen and the bar at its foot */
  h: number
  /* px in view at its lowest, and the report of how many the head of its page needs: World's sentence, or a page's name */
  peek: number
  onPeek: (px: number) => void
  /* a full briefing: the page takes the whole screen, and the globe behind it is its head */
  full?: boolean
  children: ReactNode
}) {
  const box = useRef<HTMLDivElement>(null)
  /* a pull that ended on a button must not press it */
  const pulled = useRef(false)
  const low = at === 'low' && !full
  const put = (top: number | null) => {
    const el = box.current
    if (!el) return
    el.style.transitionDuration = top == null ? '' : '0s'
    el.style.top = `${top ?? sheetTop(at, h, peek)}px`
  }
  useLayoutEffect(() => {
    if (!full) put(null)
  }, [at, h, peek, full])
  /* the page's head as far as its marked end; once that has scrolled away, the usual share of the sheet */
  useLayoutEffect(() => {
    const el = box.current,
      scroll = el?.querySelector<HTMLElement>('[data-phone-scroll]')
    if (!el || !scroll || !low) return
    const read = () => {
      const end = scroll.querySelector('[data-peek]')?.getBoundingClientRect().bottom
      onPeek(end == null || scroll.scrollTop > 0 ? PEEK : peekOf(end - el.getBoundingClientRect().top))
    }
    const seen = new ResizeObserver(read)
    for (const c of scroll.children) seen.observe(c)
    read()
    return () => seen.disconnect()
  }, [low, onPeek, children])
  /* the pull is followed on the window: a quick mouse leaves the handle before it has moved far enough to count as one */
  const pull = (e: PointerEvent) => {
    if (e.button || !e.isPrimary) return
    const from = sheetTop(at, h, peek),
      y = e.clientY
    let to = from,
      on = false
    const move = (e: globalThis.PointerEvent) => {
      if (!on && Math.abs(e.clientY - y) < MOVED) return
      on = true
      to = Math.max(sheetTop('high', h) - GIVE, Math.min(sheetTop('low', h, peek) + GIVE, from + e.clientY - y))
      put(to)
    }
    const end = (e: globalThis.PointerEvent) => {
      removeEventListener('pointermove', move)
      removeEventListener('pointerup', end)
      removeEventListener('pointercancel', end)
      if (!on) return
      put(null)
      if (e.type === 'pointercancel') return
      pulled.current = true
      const next = settle(at, to, h, peek)
      if (next !== at) onRest(next)
    }
    addEventListener('pointermove', move)
    addEventListener('pointerup', end)
    addEventListener('pointercancel', end)
  }
  return (
    <div
      ref={box}
      data-sheet={full ? 'full' : at}
      data-tour="sheet"
      onPointerDownCapture={() => {
        pulled.current = false
      }}
      onPointerDown={low ? pull : undefined}
      /* a pull that starts on a link is a pull, not a link on its way elsewhere */
      onDragStart={low ? e => e.preventDefault() : undefined}
      onClickCapture={e => {
        if (!pulled.current) return
        pulled.current = false
        e.preventDefault()
        e.stopPropagation()
      }}
      className={
        full
          ? 'absolute inset-x-0 bottom-0 top-14 z-raised flex flex-col'
          : `absolute inset-x-0 bottom-0 z-raised flex flex-col rounded-t-r3 border-t border-line2 bg-s1 transition-[top] duration-arrive ease-out ${low ? 'touch-none' : ''}`
      }
    >
      {!full && (
        <button
          type="button"
          data-handle
          aria-label={at === 'high' ? 'Make the sheet lower' : 'Make the sheet taller'}
          aria-expanded={at !== 'low'}
          onPointerDown={low ? undefined : pull}
          onClick={() => onRest(tapped(at))}
          className="tap grid h-6 w-full shrink-0 touch-none place-items-center"
        >
          <i aria-hidden className="h-1 w-10 rounded-full bg-edge" />
        </button>
      )}
      {children}
    </div>
  )
}
