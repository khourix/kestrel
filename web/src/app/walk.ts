import { useEffect, useSyncExternalStore } from 'react'

/* The lists a signal can be opened from, each in the order it shows, so ↑ and ↓ on the signal step through the one it was opened from.
   The page under it says what its lists hold; the one opened last speaks for a signal that two of them hold. */
type Walk = { ids: string[] }
let all: Walk[] = []
const subs = new Set<() => void>()
const NONE: string[] = []
const tell = () => subs.forEach(f => f())
export const useWalk = (id: string) =>
  useSyncExternalStore(
    f => {
      subs.add(f)
      return () => {
        subs.delete(f)
      }
    },
    () => all.findLast(w => w.ids.includes(id))?.ids ?? NONE,
  )
export function useSetWalk(list: string[]) {
  useEffect(() => {
    const mine = { ids: list }
    all = [...all, mine]
    tell()
    return () => {
      all = all.filter(w => w !== mine)
      tell()
    }
  }, [list])
}
