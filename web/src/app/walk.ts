import { useEffect, useSyncExternalStore } from 'react'

/* The lists a signal, a mark of the globe or a site can be opened from, each in the order it shows, so ↑ and ↓ on the page it opens step through
   the one it was opened from. The page under it says what its lists hold; the one opened last speaks for something that two of them hold.
   In World's panel what is opened takes the place of that page, whose lists are gone by then, so what they held is kept until another page
   brings its own. */
type Walk = { ids: string[] }
let all: Walk[] = []
let gone: Walk[] = []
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
    () => [...gone, ...all].findLast(w => w.ids.includes(id))?.ids ?? NONE,
  )
export function useSetWalk(list: string[]) {
  useEffect(() => {
    const mine = { ids: list }
    all = [...all, mine]
    gone = []
    tell()
    return () => {
      all = all.filter(w => w !== mine)
      gone = [...gone, mine]
      tell()
    }
  }, [list])
}
