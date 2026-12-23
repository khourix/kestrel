/* One signal in a drawer over a page that is not World: the Signals list, Satellite, Record, the Guide. On World it opens in the right
   panel instead (place/signal.tsx). It has its own address, /signal/<id>/, a theatre's or a place's (fires.irq); the page under it is kept
   in the history step (address.ts, over). Back, Escape and the cross close it and leave that page as it was. Opened by a link, a
   theatre's signal stands over the Signals page. */
import { useEffect } from 'react'
import type { Brief, Route } from '../data/data'
import { nameOf, useOneSignal } from '../data/onesignal'
import { Failed, Shape } from '../components/ui'
import { Drawer, DrawerClose, Keys, useArrowKeys } from '../components/pane'
import { useWalk } from '../app/walk'
import { SignalDetail } from './signaldetail'
import { LaneSignalDetail, PlaceSignalDetail } from './placesignal'

type Go = (r: Route, replace?: boolean) => void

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
  const { found, missing, failed, error, retry } = useOneSignal(id)
  const name = found && nameOf(found)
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
        {found?.of === 'theatre' ? (
          <SignalDetail key={id} s={found.s} brief={brief} go={go} close={close} />
        ) : found?.of === 'country' ? (
          <PlaceSignalDetail key={id} s={found.s} c={found.c} go={go} close={close} />
        ) : found ? (
          <LaneSignalDetail key={id} s={found.s} l={found.l} go={go} close={close} />
        ) : failed ? (
          <Failed what={failed} error={error} retry={retry} />
        ) : (
          !missing && <Shape kind="rows" n={6} />
        )}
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
