/* World's panels: the list on the left, the details on the right and the timeline below, laid over a globe that fills the page. Which of
   them are open, how large they are, and what they leave of the globe. Only this file knows the sizes: the map, its key, its tools and
   the panels themselves ask it, so they can never disagree. No drawing and no DOM (tests/panels.test.ts). */

/* the reader's own choice, kept in this browser. time null: not chosen, so the height of the window decides. */
export type Saved = { list: boolean; detail: boolean; time: boolean | null }
export type Side = 'list' | 'detail'
export type Panel = Side | 'time'
export const NEW: Saved = { list: true, detail: true, time: null }
export const KEY = 'ww-panels'

/* what the reader kept, whatever is in the box: a value that is not one of ours counts as not chosen */
export function read(kept: string | null): Saved {
  try {
    const v: unknown = JSON.parse(kept || '{}')
    const o = (v && typeof v === 'object' ? v : {}) as Record<string, unknown>
    return {
      list: typeof o.list === 'boolean' ? o.list : NEW.list,
      detail: typeof o.detail === 'boolean' ? o.detail : NEW.detail,
      time: typeof o.time === 'boolean' ? o.time : NEW.time,
    }
  } catch {
    return NEW
  }
}

/* one: in a window with room for one side panel, which of them that is. auto: the list on World's front, the details once something
   is open. It is never kept, so it leaves the reader's choice for a wider window alone. */
export type State = { saved: Saved; one: 'auto' | Side | 'none'; before: Before | null }
type Before = { saved: Saved; one: State['one'] }
/* home: World's front, with no place, list or mark open. bare: the address of the map alone. */
export type View = { w: number; h: number; home: boolean; bare?: boolean }

export const RAIL = 72,
  RAIL_SLIM = 60,
  TOP = 52,
  GAP = 12,
  BAR = 50,
  BAR_LIST = 220 /* px a closed list's bar is wide; the details' is 300, more where the type is larger, and as the
   list's where the window is narrow */,
  TIME = 148,
  TIME_ROW = 50
const TWO = 1240 /* px of window from which both side panels fit */
const LOW = 560 /* px of globe height under which the timeline starts as one row */
const clamp = (lo: number, v: number, hi: number) => Math.max(lo, Math.min(hi, v))

export const railOf = (w: number) => (w <= 1100 ? RAIL_SLIM : RAIL)
export const both = (w: number) => w >= TWO
/* the table of sizes in the build spec, "Layout and sizes" */
export function widthOf(p: Side, w: number): number {
  if (p === 'list') return w >= 1800 ? 460 : w >= 1440 ? 412 : w >= 1340 ? 392 : w >= TWO ? 364 : 372
  return w >= TWO ? Math.round(clamp(392, w * 0.28, 500)) : 400
}

/* the closed details' bar */
export const barOf = (w: number) => (w < 1024 ? BAR_LIST : w < 1800 ? 300 : 340)

export function isOpen(s: State, p: Panel, v: View): boolean {
  if (v.bare) return false
  if (p === 'time') return s.saved.time ?? v.h - TOP >= LOW
  if (both(v.w)) return s.saved[p]
  const one = s.one === 'auto' ? (v.home ? 'list' : 'detail') : s.one
  return one === p
}

/* a panel's own button, or its key */
export function toggle(s: State, p: Panel, v: View): State {
  const open = !isOpen(s, p, v)
  if (p !== 'time' && !both(v.w)) return { ...s, one: open ? p : 'none', before: null }
  return { ...s, saved: { ...s.saved, [p]: open }, before: null }
}
export const none = (s: State, v: View) => !(['list', 'detail', 'time'] as const).some(p => isOpen(s, p, v))
/* "Only the map": closes all three, and pressed again brings back exactly what was open. With nothing to bring back, because the
   reader closed them one by one, it opens them as a first visit has them. */
export function onlyMap(s: State, v: View): State {
  if (none(s, v)) return s.before ? { ...s.before, before: null } : { saved: NEW, one: 'auto', before: null }
  return {
    saved: { list: false, detail: false, time: false },
    one: 'none',
    before: { saved: s.saved, one: s.one },
  }
}
/* the reader went somewhere else: a panel they opened by hand gives way to the rule again, and one they closed stays closed */
export const moved = (s: State): State => (s.one === 'list' || s.one === 'detail' ? { ...s, one: 'auto' } : s)

/* what is kept in the browser: the reader's own choice. "Only the map" is a look, not a choice, so it is not kept. */
export const kept = (s: State): Saved => s.before?.saved ?? s.saved

/* what the panels leave of the globe, in px from the edges of the map (right of the rail, under the top bar) */
export type Free = { left: number; right: number; top: number; bottom: number; w: number; h: number }
const TOOLS = 456 /* px: Layers and the three colour choices side by side, with 14 px on each side */
const TOOLS_SHORT = 300 /* px: Layers alone, over the map's key */
function toolsIn(w: number, left: number, right: number): Layout['tools'] {
  const side = Math.max(left, right),
    need = w < TOOLS ? TOOLS_SHORT : TOOLS
  if (w - 2 * side >= need) return { left: side, right: side, top: GAP + 2 }
  if (w - left - right >= need) return { left, right, top: GAP + 2 }
  return { left: 0, right: 0, top: side ? GAP + BAR + 10 : GAP + 2 }
}
export type Layout = {
  open: Record<Panel, boolean>
  rail: number
  list: number
  detail: number
  /* the height of the timeline, open or as one row */
  time: number
  free: Free
  /* where the map's tools and its key stand, in px from the edges of the free space: in its middle, or in the middle of what the bars
     of closed panels leave of it, or under a bar where that is too little */
  tools: { left: number; right: number; top: number }
  /* what a narrow free space gives up, in this order, so that nothing overlaps */
  shadesInLayers: boolean
  timeDays: boolean
  key: boolean
}
export function layout(s: State, v: View): Layout {
  const open = { list: isOpen(s, 'list', v), detail: isOpen(s, 'detail', v), time: isOpen(s, 'time', v) }
  const rail = railOf(v.w),
    list = widthOf('list', v.w),
    detail = widthOf('detail', v.w),
    time = open.time ? TIME : TIME_ROW
  const left = open.list ? GAP + list : 0,
    right = open.detail ? GAP + detail : 0,
    bottom = GAP + time
  const w = Math.max(0, v.w - rail - left - right),
    h = Math.max(0, v.h - TOP - bottom)
  return {
    open,
    rail,
    list,
    detail,
    time,
    free: { left, right, top: 0, bottom, w, h },
    tools: toolsIn(w, open.list ? 0 : GAP + BAR_LIST, open.detail ? 0 : GAP + barOf(v.w)),
    shadesInLayers: w < TOOLS,
    timeDays: w >= 430,
    key: w >= 300,
  }
}
