/* What the land's colour says, and the figure beside a theatre's name on the map, which always follows it. The land is coloured by one
   scale at a time (docs/DESIGN.md): the early warning of the theatre a country is at the core of, amber to red; that theatre's attacks
   against their usual, ivory; the country's own standing danger, violet; or on a past day how much happened there, ivory as well, since
   both say what has happened. No drawing and no DOM here (tests/land.test.ts). */
import { chanceWord, warnPct, type BriefTheatre } from '../data/data'
import { stateOf, timesUsual, timesWord } from '../data/list'

export type Shade = 'warning' | 'usual' | 'danger'
/* the scale of a past day, which the reader does not choose: the day does */
export type Tint = Shade | 'day'
export const SHADES: Record<Tint, { name: string; says: string }> = {
  warning: { name: 'Early warning', says: 'The chance of a jump in attacks in the next four weeks' },
  usual: { name: 'Against usual', says: 'Attacks in the last four weeks counted, over the usual four' },
  danger: {
    name: 'Standing danger',
    says: 'The chance of a serious escalation within 30 days, from the past record',
  },
  day: { name: 'What happened', says: 'How much was recorded there on that day' },
}
/* the attacks of four weeks over the usual four, from which a theatre is coloured, and from which it is coloured strongly */
export const ABOVE = 1.2,
  TWICE = 2
const FEW = 5 /* where none is usual, this many attacks are not yet worth a colour */
const NAMED = 0.12 /* the standing danger from which a name carries it */

type Row = Pick<BriefTheatre, 'warning' | 'level'>
/* 0, 1 or 2: as usual, above usual, over twice the usual */
export function usualStep(t: Row | undefined): 0 | 1 | 2 {
  if (!t) return 0
  const r = timesUsual(t.warning)
  if (r == null) return (t.warning?.last4 ?? 0) > FEW ? 2 : 0
  return r >= TWICE ? 2 : r >= ABOVE ? 1 : 0
}
/* 0, 1 or 2: nothing, something, or much on a past day */
export const MUCH = 3
export const eventStep = (n: number): 0 | 1 | 2 => (n >= MUCH ? 2 : n ? 1 : 0)
/* a theatre's step for each country at its core, by ISO3 in upper case: the highest among the theatres it is at the core of */
export function byCore(
  outlines: { id: string; members: string[] }[],
  stepOf: (theatre: string) => number,
): Record<string, number> {
  const out: Record<string, number> = {}
  for (const o of outlines) {
    const n = stepOf(o.id)
    if (n) for (const c of o.members) out[c] = Math.max(out[c] ?? 0, n)
  }
  return out
}
/* what stands beside a theatre's name, or null for a name alone. danger: the highest standing danger among its core countries. */
export function figure(t: Row, shade: Tint, danger?: number | null): string | null {
  if (shade === 'day') return null
  if (shade === 'danger') return danger != null && danger >= NAMED ? chanceWord(danger) : null
  const times = () => (timesUsual(t.warning) == null ? timesWord(t.warning) : `${timesWord(t.warning)} usual`)
  if (shade === 'usual') return usualStep(t) ? times() : null
  const s = stateOf(t)
  if (s === 'steady') return null
  if (s === 'flaring') return usualStep(t) === 2 ? times() : 'Flaring up'
  return t.warning && t.warning.by !== 'hit' && t.warning.by !== 'few' ? warnPct(t.warning.p) : 'Watch'
}
