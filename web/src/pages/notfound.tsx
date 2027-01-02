import { useEffect } from 'react'
import { Search } from 'lucide-react'
import { type Route } from '../data/data'
import { Lnk } from '../components/ui'
import { NAME } from '../data/brand'

/* An address that does not exist says so (proposal 28): a mistyped or old link to a page, a theatre, a base or a signal gets one
   page that names what is missing and offers search, World, Places and the nearest real list, instead of opening World in silence,
   blaming the data run, or filtering a list down to nothing. */
export type Missing = 'page' | 'theatre' | 'site' | 'lane' | 'signal' | 'country'
/* the list the missing thing would have been in, beside World and Places */
const LIST: Partial<Record<Missing, [string, Route]>> = {
  site: ['Every site', { v: 'places', q: { kind: 'site' } }],
  lane: ['Every sea lane', { v: 'places', q: { kind: 'lane' } }],
  signal: ['Every signal', { v: 'signals' }],
}
/* a place's page that finds there is no such place hands over to this page, so it is never drawn beside World's map and its days */
export type Gone = { kind: Missing; id: string }
export function NoSuch({ kind, id }: Gone) {
  useEffect(() => {
    dispatchEvent(new CustomEvent<Gone>('ww-missing', { detail: { kind, id } }))
  }, [kind, id])
  return null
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
  const list = LIST[kind]
  /* the tab's title says so too; App reads the mark when it sets the title */
  useEffect(() => {
    const d = document.documentElement.dataset
    d.nf = '1'
    document.title = `Not found · ${NAME}`
    return () => {
      delete d.nf
    }
  }, [])
  const btn =
    'tap inline-flex min-h-10 items-center rounded-r2 border border-line2 px-4 text-xs text-fg hover:border-fg3 max-[899px]:min-h-11'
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
        The link may be mistyped, or it may point at something {NAME} no longer watches.
      </p>
      {/* the search itself, where a reader looks for it: a press or a key opens it */}
      <button
        type="button"
        onClick={openSearch}
        className="mt-4 flex h-11 w-full items-center gap-3 rounded-r2 border border-edge bg-s1 px-4 text-left text-sm text-fg2 transition-colors duration-hover hover:border-fg3 hover:text-fg"
      >
        <Search size={16} aria-hidden />
        Search theatres, places, signals
      </button>
      <div className="mt-3 flex flex-wrap gap-2">
        <Lnk to={{ v: 'brief' }} go={go} className={btn}>
          World
        </Lnk>
        <Lnk to={{ v: 'places' }} go={go} className={btn}>
          Places
        </Lnk>
        {list && (
          <Lnk to={list[1]} go={go} className={btn}>
            {list[0]}
          </Lnk>
        )}
      </div>
    </section>
  )
}
