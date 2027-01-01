/* What is chosen, and how it moves (docs/DESIGN.md, "Motion"): one mark that glides from the old choice to the new, in place of one that
   goes out here and comes on there. The edge that leads runs ahead and the one behind it follows, so it stretches on the way and closes
   up as it lands. The idea is affectUI's segmented control and switch (github.com/flohoeller/affectui, MIT); the drawing is a clip over an
   element that never changes size, so nothing is laid out again on the way, and corners stay round. styles.css, .ww-glide. */
import { useLayoutEffect, useRef } from 'react'
import { Bookmark } from 'lucide-react'

const CHOSEN = ['pressed="true"', 'selected="true"', 'checked="true"', 'current]:not([aria-current="false"']
  .map(a => `:scope > [aria-${a}]`)
  .join(',')

/* The mark of the chosen one of its siblings, which say it themselves (aria-pressed, -selected, -checked or -current). It stands first
   among them in a box that is positioned.
   A line (the default) is always there. A pill is there only while it travels: at rest the chosen option has its own ground, as it has
   without this. On its way it lies over the options and holds their words in the chosen colours, so that a letter changes colour where
   the edge passes it, and no word is ever ink on ink.
   on: what is chosen now, and n: how many there are; either one changing places the mark again.
   inset: px it stops short of the option at both ends, or 'text' to be as long as its words. len: px long and centred on the option,
   whatever the option's own length. */
export function Glide({
  on,
  n,
  axis = 'x',
  pill = false,
  inset = 0,
  len,
  className,
}: {
  on: string | null | undefined
  n?: number
  axis?: 'x' | 'y'
  pill?: boolean
  inset?: number | 'text'
  len?: number
  className: string
}) {
  const ref = useRef<HTMLElement>(null),
    /* where it stands: px before it, after it and in all, as last set */
    was = useRef<[from: number, to: number, all: number] | null>(null)
  useLayoutEffect(() => {
    const el = ref.current,
      box = el?.parentElement
    if (!el || !box) return
    const options = [...box.children].filter((c): c is HTMLElement => c instanceof HTMLElement && c !== el)
    const place = (glide: boolean) => {
      const at = box.querySelector<HTMLElement>(CHOSEN),
        zero = el.getBoundingClientRect()
      const span = (o: HTMLElement) => {
        const r = o.getBoundingClientRect()
        return axis === 'x' ? [r.left - zero.left, r.width] : [r.top - zero.top, r.height]
      }
      const [start, long] = at ? span(at) : [0, 0]
      if (!at || !long) {
        el.style.opacity = '0'
        was.current = null
        return
      }
      const all = Math.max(...options.map(o => span(o)[0] + span(o)[1])),
        cut = len != null ? (long - len) / 2 : inset === 'text' ? parseFloat(getComputedStyle(at).paddingLeft) : inset,
        now: [number, number, number] = [start + cut, all - start - long + cut, all],
        old = was.current
      if (old?.every((v, i) => Math.abs(v - now[i]) < 0.1)) return
      was.current = now
      /* the first place, and one that a new width or a loaded font gave it, is taken at once */
      const travel = glide && old != null
      el.style.transition = travel ? '' : 'none'
      if (travel) el.dataset.way = now[0] >= old[0] ? 'on' : 'back'
      if (travel && pill) {
        box.dataset.gliding = ''
        el.replaceChildren(...options.map(o => words(o, at, zero)))
      }
      el.style.opacity = ''
      el.style[axis === 'x' ? 'width' : 'height'] = `${all}px`
      el.style.setProperty('--glide-from', `${now[0]}px`)
      el.style.setProperty('--glide-to', `${now[1]}px`)
      /* asked for now, so that the next change starts from here */
      const moves = el.getAnimations()
      if (!travel) el.style.transition = ''
      if (pill && box.dataset.gliding != null)
        void Promise.allSettled(moves.map(a => a.finished)).then(() => {
          if (was.current !== now) return
          at.style.transition = 'none'
          delete box.dataset.gliding
          el.replaceChildren()
          void getComputedStyle(at).color
          at.style.transition = ''
        })
    }
    place(true)
    const seen = new ResizeObserver(() => place(false))
    for (const o of options) seen.observe(o)
    return () => seen.disconnect()
  }, [on, n, axis, pill, inset, len])
  return (
    <i
      ref={ref}
      aria-hidden
      data-glide={axis}
      data-pill={pill || undefined}
      className={`ww-glide pointer-events-none absolute not-italic ${axis === 'x' ? 'left-0' : 'top-0'} ${className}`}
    />
  )
}
/* an option's words where they stand, as they look when it is the chosen one */
function words(o: HTMLElement, chosen: HTMLElement, zero: DOMRect) {
  const r = o.getBoundingClientRect(),
    copy = document.createElement('span'),
    line = copy.appendChild(document.createElement('span'))
  copy.className = chosen.className
  copy.style.cssText = `left:${r.left - zero.left}px;top:${r.top - zero.top}px;width:${r.width}px;height:${r.height}px`
  line.append(...[...o.childNodes].map(c => c.cloneNode(true)))
  return copy
}

/* The look of a switch. The control around it has the role, the name and the press; its thumb is the same mark, and leans toward where
   it will go while it is held. */
export const SwitchLook = ({ on, size = 'md' }: { on: boolean; size?: 'sm' | 'md' }) => (
  <span
    aria-hidden
    data-on={on || undefined}
    data-size={size}
    className={`ww-switch relative block shrink-0 rounded-full border transition-colors duration-leave ${on ? 'border-sel bg-sel' : 'border-line2 bg-s3'}`}
  >
    <i className={`ww-glide absolute inset-0 ${on ? 'bg-selink' : 'bg-fg2'}`} data-way={on ? 'on' : 'back'} />
  </span>
)

/* The bookmark of a place that is followed: it fills from its foot, and empties the same way */
export const Kept = ({ on, size, strokeWidth }: { on: boolean; size: number; strokeWidth: number }) => (
  <span aria-hidden className="grid [&>*]:[grid-area:1/1]">
    <Bookmark size={size} strokeWidth={strokeWidth} />
    <Bookmark size={size} strokeWidth={strokeWidth} fill="currentColor" data-on={on || undefined} className="ww-fill" />
  </span>
)
