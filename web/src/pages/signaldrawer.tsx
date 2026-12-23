/* One signal, in one drawer, over whichever page it was opened from: the Signals list, a place's Signals tab, World. It has its own
   address, /signal/<id>/, a theatre's or a place's (fires.irq); the page under it is kept in the history step (address.ts, over). Back,
   Escape and the cross close it and leave that page as it was. Opened by a link, it stands over the list the signal belongs to. */
import { useEffect, type ReactNode } from 'react'
import { useCountry, useLane, usePlaces, useSignals, type Brief, type Route } from '../data/data'
import { Failed, Shape } from '../components/ui'
import { Drawer, DrawerClose, Keys, useArrowKeys } from '../components/pane'
import { useWalk } from '../app/walk'
import { SignalDetail } from './signals'
import { LaneSignalDetail, PlaceSignalDetail, placeSignalId } from './placesignal'

type Go = (r: Route, replace?: boolean) => void
type Found = { name?: string; missing?: boolean; body: ReactNode }

/* a theatre's or the world's signal, from the signals index */
function useTheatreSignal(id: string, on: boolean, brief: Brief, go: Go, close: ReactNode): Found {
  const q = useSignals(on)
  if (!on) return { body: null }
  const s = q.data?.signals.find(x => x.id === id)
  if (s) return { name: s.label, body: <SignalDetail key={id} s={s} brief={brief} go={go} close={close} /> }
  if (q.data) return { missing: true, body: null }
  return {
    body: q.isError ? (
      <Failed what="the signals" error={q.error} retry={() => q.refetch()} />
    ) : (
      <Shape kind="rows" n={6} />
    ),
  }
}
/* a country's or a sea lane's signal, from the place's own file */
function usePlaceSignal(id: string, go: Go, close: ReactNode): Found {
  const p = placeSignalId(id)
  /* a country or a lane by places.json's kind; the id's length (a country's code has three letters) only until it loads */
  const row = usePlaces().data?.places.find(r => r.id === p?.place && (r.k === 'c' || r.k === 'l'))
  const country = row ? row.k === 'c' : p?.kind === 'country'
  const cq = useCountry(p?.place ?? '', !!p && country)
  const lq = useLane(p?.place ?? '', !!p && !country)
  if (!p) return { body: null }
  const q = country ? cq : lq
  const c = country ? cq.data : undefined,
    l = country ? undefined : lq.data
  const cs = c?.signals?.find(x => x.id === p.family),
    ls = l?.signals.find(x => x.id === p.family)
  if (c && cs)
    return { name: `${c.name}: ${cs.label}`, body: <PlaceSignalDetail key={id} s={cs} c={c} go={go} close={close} /> }
  if (l && ls)
    return { name: `${l.name}: ${ls.label}`, body: <LaneSignalDetail key={id} s={ls} l={l} go={go} close={close} /> }
  if (q.data) return { missing: true, body: null }
  return {
    body: q.isError ? (
      <Failed what={`the ${country ? 'country' : 'sea lane'}`} error={q.error} retry={() => q.refetch()} />
    ) : (
      <Shape kind="rows" n={6} />
    ),
  }
}

export function SignalDrawer({
  id,
  brief,
  go,
  onClose,
  onName,
  onMissing,
  width,
  phone,
}: {
  /* null: closed */
  id: string | null
  brief: Brief
  go: Go
  onClose: () => void
  /* the signal's name, for the page's title */
  onName: (name: string) => void
  /* this run has no such signal */
  onMissing: (id: string) => void
  width: string
  phone: boolean
}) {
  return (
    <Drawer open={!!id} onClose={onClose} label="The selected signal" width={width} phone={phone}>
      {id && <Open id={id} {...{ brief, go, onClose, onName, onMissing }} />}
    </Drawer>
  )
}

function Open({
  id,
  brief,
  go,
  onClose,
  onName,
  onMissing,
}: {
  id: string
  brief: Brief
  go: Go
  onClose: () => void
  onName: (name: string) => void
  onMissing: (id: string) => void
}) {
  const close = <DrawerClose onClose={onClose} label="Close the signal" />
  const own = id.includes('.')
  const a = useTheatreSignal(id, !own, brief, go, close),
    b = usePlaceSignal(own ? id : '', go, close)
  const { name, missing, body } = own ? b : a
  useEffect(() => {
    if (name) onName(name)
  }, [name])
  useEffect(() => {
    if (missing) onMissing(id)
  }, [missing, id])
  /* ↑ ↓ step through the list this signal was opened from, as it is filtered */
  const walk = useWalk(id),
    at = walk.indexOf(id)
  const step = (d: number) => {
    const to = at < 0 ? undefined : walk[at + d]
    if (to) go({ v: 'signal', id: to })
  }
  useArrowKeys(
    at >= 0,
    () => step(-1),
    () => step(1),
    'y',
  )
  return (
    <>
      <div className="scroll-thin flex min-h-0 flex-1 flex-col overflow-y-auto" data-signal-open={id}>
        {!name && <div className="flex justify-end px-5 pt-4">{close}</div>}
        {body}
      </div>
      <div className="flex h-10 shrink-0 items-center justify-between border-t border-line px-5">
        <Keys items={[...(at >= 0 ? [[['↑', '↓'], 'next signal'] as [string[], string]] : []), [['Esc'], 'close']]} />
        {at >= 0 && (
          <span className="num text-2xs text-fg3">
            {at + 1} of {walk.length}
          </span>
        )}
      </div>
    </>
  )
}
