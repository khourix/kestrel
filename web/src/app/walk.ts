import { useEffect, useSyncExternalStore } from 'react'

/* The list a signal was opened from, in the order it shows, so ↑ and ↓ in the signal's drawer step through it. The page under the
   drawer says what its list holds; a page with no list of signals says nothing. */
let ids: string[] = []
const subs = new Set<() => void>()
const set = (next: string[]) => {
  if (next.length === ids.length && next.every((x, i) => x === ids[i])) return
  ids = next
  subs.forEach(f => f())
}
export const useWalk = () =>
  useSyncExternalStore(
    f => {
      subs.add(f)
      return () => {
        subs.delete(f)
      }
    },
    () => ids,
  )
export function useSetWalk(list: string[]) {
  useEffect(() => set(list), [list])
  useEffect(() => () => set([]), [])
}
