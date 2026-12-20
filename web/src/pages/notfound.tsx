import { useEffect } from 'react'
import { Search } from 'lucide-react'
import { type Route } from '../data/data'
import { Lnk } from '../components/ui'
import { NAME } from '../data/brand'

/* An address that does not exist says so (proposal 28): a mistyped or old link to a page, a theatre, a base or a signal gets one
   page that names what is missing and offers search, the nearest real list and World, instead of opening World in silence,
   blaming the data run, or filtering a list down to nothing. */
export type Missing = 'page' | 'theatre' | 'site' | 'lane' | 'signal' | 'country'
const LIST: Record<Missing, [string, Route]> = {
  page: ['The Guide', { v: 'glossary' }],
  theatre: ['All theatres, on World', { v: 'brief' }],
  site: ['Every place', { v: 'places', q: { kind: 'site' } }],
  lane: ['Every sea lane', { v: 'places', q: { kind: 'lane' } }],
  signal: ['Every signal', { v: 'signals' }],
  country: ['Every country', { v: 'places', q: { kind: 'country' } }],
}
export const openSearch = () => dispatchEvent(new Event('ww-search'))

export function NotFound({
  kind,
  id,
  go,
  phone = false,
}: {
  kind: Missing
  id?: string
  go: (r: Route) => void
  phone?: boolean
}) {
  const [label, to] = LIST[kind]
  /* the tab's title says so too; App reads the mark when it sets the title */
  useEffect(() => {
    const d = document.documentElement.dataset
    d.nf = '1'
    document.title = `Not found · ${NAME}`
    return () => {
      delete d.nf
    }
  }, [])
  const btn = 'tap inline-flex min-h-10 items-center gap-2 rounded-r2 px-4 text-xs'
  return (
    <section
      aria-labelledby="nf-h"
      className={`mx-auto w-full max-w-[600px] ${phone ? 'px-4 pb-6 pt-5' : 'px-6 pt-[12vh]'}`}
    >
      <p className="eyebrow">Not found</p>
      <h1 id="nf-h" className={`mt-2 font-semibold leading-tight tracking-tighter ${phone ? 'text-lg' : 'text-xl'}`}>
        {kind === 'page' ? (
          'There is no page at this address.'
        ) : (
          <>
            There is no {kind === 'lane' ? 'sea lane' : kind}
            {id ? (
              <>
                {' '}
                called “<span className="[overflow-wrap:anywhere]">{id}</span>”
              </>
            ) : (
              ''
            )}{' '}
            in {NAME}.
          </>
        )}
      </h1>
      <p className="mt-2 max-w-[56ch] font-serif text-md leading-normal text-fg2 [text-wrap:pretty]">
        {kind === 'page' && id ? (
          <>
            <span className="font-mono text-xs">{id}</span> is not an address {NAME} knows.{' '}
          </>
        ) : null}
        The link may be mistyped, or it may point at something {NAME} no longer watches. Search for it, or start from a
        list.
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" onClick={openSearch} className={`${btn} bg-sel font-medium text-selink`}>
          <Search size={14} aria-hidden />
          Search {NAME}
        </button>
        {kind !== 'theatre' && (
          <Lnk to={to} go={go} className={`${btn} border border-line2 text-fg hover:border-fg3`}>
            {label}
          </Lnk>
        )}
        <Lnk to={{ v: 'brief' }} go={go} className={`${btn} border border-line2 text-fg hover:border-fg3`}>
          {kind === 'theatre' ? label : 'World'}
        </Lnk>
      </div>
    </section>
  )
}
