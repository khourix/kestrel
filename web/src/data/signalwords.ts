/* How a signal's state, its place and its dates are said, on the Signals page and on one signal's own. */
import { short, shortDate, type Brief, type Signal } from './data'

/* the pipeline's words (contract.py, share.py): a signal is scoring when its status is ok and it has a reading; strong at 3 or more
   from its usual (brief counts.strong), unusual at 2. For most series that is 3 SD; an action series ("step", travel-advisory level
   sums) reads 3 per level it moved in 14 days, a rating series ("event", CrisisWatch) 2.5 per point of its rating (stats.STEP_Z,
   stats.EVENT_Z), so those are not in SD */
export const scoring = (s: Pick<Signal, 'status' | 'z'>) => s.status === 'ok' && s.z != null
export const isStrong = (s: Pick<Signal, 'status' | 'z'>) => scoring(s) && Math.abs(s.z!) >= 3
export const inSD = (s: Pick<Signal, 'event'>) => s.event !== 'step' && s.event !== 'event'
export const STATUS: Record<string, string> = {
  ok: 'scoring',
  collecting: 'collecting history',
  awaiting_key: 'needs a free key',
  error: 'failed this run',
  place: 'not scored here',
  late: 'late',
}
export const where = (brief: Brief, id: string) =>
  id === 'global' ? 'Worldwide' : short(brief.theatres.find(t => t.id === id)?.name || id)
export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
/* dates with the year when it is not this one: "13 Nov", "4 Mar 2024", a month "Oct 2026" */
const thisYear = new Date().getUTCFullYear()
export const longDate = (d: string, monthly = false) => {
  if (monthly || d.length === 7) d = d.slice(0, 7)
  if (d.length === 7)
    return new Date(d + '-01T00:00Z')
      .toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' })
      .replace('Sept', 'Sep')
  return shortDate(d.slice(0, 10)) + (+d.slice(0, 4) === thisYear ? '' : ' ' + d.slice(0, 4))
}
/* how a theatre's count was made, where its countries have the same signal */
export const basisWords = (s: Signal) =>
  s.basis === 'summed'
    ? s.context
      ? "The theatre's core countries added up. It does not yet move closely enough with the count over the theatre's whole area, so that count stays in the score and this one is shown for comparison."
      : "The theatre's core countries added up, from each country's own record."
    : s.replacedBy
      ? "Counted over the theatre's area. The theatre is now scored on its countries added up, so this one is kept out of the score."
      : "Counted over the theatre's area: none of its countries has this signal on its own yet."
/* "every 6 hours" at the start of a line */
export const capital = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s)
/* a signal's name inside a sentence: "port calls", but "Wikipedia views" and "GPS" */
export const lowerFirst = (s: string) =>
  /^[A-Z][a-z]/.test(s) && !s.startsWith('Wikipedia') ? s[0].toLowerCase() + s.slice(1) : s
