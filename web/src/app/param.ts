import { useCallback, useState } from 'react'
import { plainQuery } from './address'

/* A choice within a page that is part of its address: /site/<id>/?tab=history, /record/?tab=wires, /ground/?show=changed. It changes
   the address in place, never as a step in history, so a reload, Back and a copied link all find it, and Back still leaves the page.
   The page's usual choice leaves the address bare. A value the page does not know is read as the usual one. */
export function useParam<T extends string | null>(key: string, usual: T, ok: readonly string[]): [T, (v: T) => void] {
  const [v, set] = useState<T>(() => {
    const x = new URLSearchParams(location.search).get(key)
    return x && ok.includes(x) ? (x as T) : usual
  })
  const put = useCallback(
    (next: T) => {
      set(next)
      if ((history.state as { over?: unknown } | null)?.over) return // a signal's drawer has the address
      const u = new URL(location.href)
      if (next == null || next === usual) u.searchParams.delete(key)
      else u.searchParams.set(key, next)
      u.search = plainQuery(u.search)
      history.replaceState(history.state, '', u.href)
    },
    [key, usual],
  )
  return [v, put]
}
