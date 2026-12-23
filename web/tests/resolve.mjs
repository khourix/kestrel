/* Lets a test load the app's own files (npm test loads this first). They import each other without an ending ('../data/data'), as Vite
   reads them, and Node wants one: a relative import that has none is tried as .ts. data.ts also asks the page for its address as it
   loads, so there is a page with an address and nothing else. */
import { register } from 'node:module'
if (!import.meta.url.endsWith('?hooks')) {
  register(import.meta.url + '?hooks')
  globalThis.document ??= { querySelector: () => null }
  globalThis.location ??= new URL('http://localhost/')
}

export async function resolve(to, from, next) {
  if (!/^\.\.?\//.test(to) || /\.\w+$/.test(to)) return next(to, from)
  return next(to + '.ts', from)
}
