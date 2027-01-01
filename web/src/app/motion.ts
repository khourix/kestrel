import { cubicBezier } from 'motion/react'

/* The motion, corner and layer tokens: one source for both CSS and JavaScript (audit D1; docs/DESIGN.md).

   Four durations and four curves, IBM Carbon's (packages/motion/tokens/motion.tokens.json): EASE, productive entrance, for nearly
   everything (hover, colour, what arrives over a few px); EASE_LAND, expressive entrance, for a large surface arriving (a panel, a
   drawer, a sheet); EASE_EXIT, productive exit, for what leaves; EASE_X, expressive standard, for what travels (a row re-ranking, digits
   rolling, the globe beside a panel, the tour's spotlight, a line drawing on, a lamp lighting). None overshoots. EASE still moves at a
   fifth of its mean speed when it ends: nothing to see over 6 px, but a panel of 440 px would stop dead from 6 px a frame, so what
   crosses the screen takes EASE_LAND, which ends at rest. 240 and 400 ms are Carbon's moderate-02 and slow-01. hover 120 ms: hover,
   press, a colour. leave 180 ms: anything leaving, a switch. arrive 240 ms: a panel, a drawer or a sheet arriving, the mark of what is
   chosen gliding to the next choice. travel 400 ms: anything that travels.
   Nothing loops. Reduced motion turns every move into a cut (styles.css). The map's camera flights (600 to 1200 ms by distance) are
   the map library's own and are marked where they are set.

   applyTokens() writes these onto the page's root as CSS variables (--t-hover, --t-leave, --t-arrive, --t-travel, --ease, --ease-exit,
   --ease-land, --ease-x, and the five layers --z-*) before the first render, so styles.css and the Tailwind utilities (duration-hover,
   z-overlay, the default transition curve) read the same numbers that motion code reads from T, MS and EASE. scripts/lint-tokens.mjs
   rejects a raw value anywhere else in src/. */
export const MS = { hover: 120, leave: 180, arrive: 240, travel: 400 } as const
export const T = {
  hover: MS.hover / 1000,
  leave: MS.leave / 1000,
  arrive: MS.arrive / 1000,
  travel: MS.travel / 1000,
} as const
export const EASE = [0, 0, 0.38, 0.9] as const
export const EASE_LAND = [0, 0, 0.3, 1] as const
export const EASE_EXIT = [0.2, 0, 1, 0.9] as const
export const EASE_X = [0.4, 0.14, 0.3, 1] as const
const bezier = (e: readonly number[]) => `cubic-bezier(${e.join(',')})`
export const EASE_CSS = bezier(EASE)
export const EASE_LAND_CSS = bezier(EASE_LAND)
export const EASE_EXIT_CSS = bezier(EASE_EXIT)
export const EASE_X_CSS = bezier(EASE_X)
/* the same curve as a function of time, for what takes neither CSS nor four numbers: the map library's camera. It is Bézier Easing
   (github.com/gre/bezier-easing), in the copy that motion carries. */
export const easeX = cubicBezier(...EASE_X)

/* What a finger lets go of keeps the finger's speed, as the CSS easing of a spring that never passes its end (critically damped). dist:
   px still to go; v: px a second toward the rest, negative when the finger was on its way from it. A throw too fast for the spring to
   brake in time is braked to the fastest that it can. */
const STIFF = 9 /* at the end of its duration a thousandth of the way is left */
export function release(dist: number, v: number, ms: number = MS.travel): string {
  const v0 = dist ? Math.max(-STIFF, Math.min(STIFF, (v * ms) / 1000 / dist)) : 0
  const at = (t: number) => 1 - (1 + (STIFF - v0) * t) * Math.exp(-STIFF * t)
  const end = at(1),
    steps = 24
  return `linear(${Array.from({ length: steps + 1 }, (_, i) => +(at(i / steps) / end).toFixed(4)).join(',')})`
}
/* Corners: 4, 8 and 12 px (rounded-r1, -r2, -r3) and the pill (rounded-full). Defined in styles.css @theme, the only CSS-only token. */
/* Five layers, low to high: raised (over the map or a pane), sticky (sticky bars inside a scroll), chrome (the header, the rail and the
   tab bar, a drawer), overlay (popovers, sheets, dialogs, toasts), top (the explainer, alerts, the tour) */
export const Z = { raised: 10, sticky: 20, chrome: 30, overlay: 50, top: 90 } as const

export function applyTokens(root: HTMLElement = document.documentElement) {
  for (const [k, v] of Object.entries(MS)) root.style.setProperty(`--t-${k}`, `${v}ms`)
  root.style.setProperty('--ease', EASE_CSS)
  root.style.setProperty('--ease-land', EASE_LAND_CSS)
  root.style.setProperty('--ease-exit', EASE_EXIT_CSS)
  root.style.setProperty('--ease-x', EASE_X_CSS)
  for (const [k, v] of Object.entries(Z)) root.style.setProperty(`--z-${k}`, String(v))
}
