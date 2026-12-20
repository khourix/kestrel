/* WarWatch's addresses (audit S1: kept apart from the page so their rules have unit tests, tests/address.test.ts). No DOM here:
   the root and the current address are passed in by data.ts. */
export type Route =
  | { v: 'brief' }
  | { v: 'theatre'; id: string; tab?: string }
  | { v: 'base'; id: string }
  | { v: 'signal'; id: string }
  | { v: 'signals'; th?: string; place?: string; group?: string }
  | { v: 'record' }
  | { v: 'map' }
  | { v: 'ground' }
  | { v: 'glossary'; term?: string }
  | { v: 'wall' }
  | { v: 'country'; id?: string; tab?: string }
  | { v: 'notfound'; kind: 'page' | 'theatre' | 'base' | 'signal' | 'country'; id?: string }

/* A country's tabs (KESTREL_SPEC.md 8.3): Overview is the country's own address, the others a step below it */
export const COUNTRY_TABS = ['now', 'signals', 'ground', 'history', 'context']
/* ids (section 4.3): a country is its ISO3 code in lower case; a signal of a place is its family, a dot and the place's id, where a
   three-character place id is a country's code */
const COUNTRY_ID = /^[a-z]{3}$/
const okSignal = (id: string) => {
  const dot = id.indexOf('.')
  if (dot < 0) return true
  const [fam, place] = [id.slice(0, dot), id.slice(dot + 1)]
  return /^[a-z_]+$/.test(fam) && (place.length === 3 ? COUNTRY_ID.test(place) : /^[a-z0-9_]+$/.test(place))
}

/* Routes are real paths under the root, so each theatre can carry its own share card: /warwatch/iran/, /warwatch/iran/ground/,
   /warwatch/base/<id>/, /warwatch/signal/<id>/, /warwatch/signals/, /warwatch/ground/, /warwatch/record/, /warwatch/map/, /warwatch/guide/, /warwatch/wall/,
   /warwatch/country/ and /warwatch/country/<iso3>/ (a country's ISO3 code in lower case, which no theatre uses) with its tabs
   /warwatch/country/<iso3>/<tab>/. An id that breaks its kind's rule opens Not found for that kind.
   The Guide's old address, /warwatch/glossary/, still opens it, and the app swaps the address bar to /guide/ (audit S5). */
const VIEWS = ['base', 'signal', 'signals', 'record', 'map', 'ground', 'guide', 'glossary', 'wall', 'country']
export function parsePath(rel: string): Route {
  const q = new URLSearchParams(rel.split('#')[0].split('?')[1] || '')
  const p = rel
    .split(/[?#]/)[0]
    .split('/')
    .filter(x => x && x !== 'index.html')
    .map(decodeURIComponent)
  if (p[0] === 'base' && p[1]) return { v: 'base', id: p[1] }
  if (p[0] === 'signal' && p[1])
    return okSignal(p[1]) ? { v: 'signal', id: p[1] } : { v: 'notfound', kind: 'signal', id: p[1] }
  if (p[0] === 'signals') {
    const place = q.get('place'),
      group = q.get('group')
    return { v: 'signals', th: p[1], ...(place ? { place } : {}), ...(group ? { group } : {}) }
  }
  if (p[0] === 'record') return { v: 'record' }
  if (p[0] === 'map') return { v: 'map' }
  if (p[0] === 'ground') return { v: 'ground' }
  if (p[0] === 'guide' || p[0] === 'glossary') return { v: 'glossary' }
  if (p[0] === 'wall') return { v: 'wall' }
  if (p[0] === 'country') {
    if (!p[1]) return { v: 'country' }
    if (!COUNTRY_ID.test(p[1])) return { v: 'notfound', kind: 'country', id: p[1] }
    if (!p[2]) return { v: 'country', id: p[1] }
    if (p[2] === 'now' || !COUNTRY_TABS.includes(p[2]) || p[3])
      return { v: 'notfound', kind: 'page', id: `/${p.join('/')}/` }
    return { v: 'country', id: p[1], tab: p[2] }
  }
  if (p[0] && !VIEWS.includes(p[0])) return { v: 'theatre', id: p[0], tab: p[1] }
  return { v: 'brief' }
}
export const pathFor = (r: Route, here = '') =>
  r.v === 'brief'
    ? ''
    : r.v === 'notfound'
      ? here.replace(/^\//, '')
      : r.v === 'theatre'
        ? `${r.id}/${r.tab && r.tab !== 'now' ? r.tab + '/' : ''}`
        : r.v === 'base' || r.v === 'signal'
          ? `${r.v}/${encodeURIComponent(r.id)}/`
          : r.v === 'signals'
            ? `signals/${r.th ? r.th + '/' : ''}${signalsQuery(r)}`
            : r.v === 'glossary'
              ? `guide/${r.term ? '#' + r.term : ''}`
              : r.v === 'country'
                ? `country/${r.id ? r.id + '/' + (r.tab && r.tab !== 'now' ? r.tab + '/' : '') : ''}`
                : `${r.v}/`
function signalsQuery(r: { place?: string; group?: string }) {
  const q = new URLSearchParams()
  if (r.place) q.set('place', r.place)
  if (r.group) q.set('group', r.group)
  const s = q.toString()
  return s ? '?' + s : ''
}
/* old hash links are read only where they lived: the root (the old page) and /next/ (the preview); elsewhere a hash is an anchor.
   rel is the path under the root */
export const isLegacyPath = (rel: string) => /^(index\.html)?$/.test(rel) || /^next\/?(index\.html)?$/.test(rel)

/* Links from before the switch-over still work: the preview's #/theatre/iran/now and the old page's #iran/signals, #signals?q=…, #record */
export function legacyHash(h: string): Route | null {
  const raw = decodeURIComponent(h.replace(/^#/, ''))
  if (!raw) return null
  if (raw.startsWith('/')) {
    const p = raw.split('/').filter(Boolean)
    return p[0] === 'theatre' && p[1] ? { v: 'theatre', id: p[1], tab: p[2] } : parsePath(p.join('/'))
  }
  const [a, b] = raw.split('?')[0].split('/')
  if (a === 'overview' || a === 'region') return { v: 'brief' }
  if (a === 'signals') return { v: 'signals' }
  if (a === 'activity' || a === 'assets') return { v: 'map' }
  if (a === 'record' || a === 'settings' || a === 'system') return { v: 'record' }
  if (/^[a-z_]+$/.test(a))
    return {
      v: 'theatre',
      id: a,
      tab: b === 'signals' || b === 'markets' ? 'signals' : b === 'history' || b === 'alerts' ? 'history' : undefined,
    }
  return null
}
