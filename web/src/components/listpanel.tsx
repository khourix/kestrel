/* The list beside an open place: theatres, countries, a theatre's sites or the sea lanes. At 1200 px and up it stands in a column of its
   own. Under that a place's crumbs hold a button that opens it: over the map on a laptop or a tablet on its side, over the page on a
   tablet held upright or a phone. App says which list it is and opens it; the crumbs draw the button (Crumbs, pages/views.tsx). */
import { createContext, useContext } from 'react'
import { ArrowLeft, List } from 'lucide-react'
import { DrawerClose } from './pane'

export const ListPanel = createContext<{ label: string; on: boolean; toggle: () => void } | null>(null)
/* set inside the opened panel, where the list's head needs a way to close it */
export const ListClose = createContext<(() => void) | null>(null)

export function ListButton() {
  const panel = useContext(ListPanel)
  if (!panel) return null
  return (
    <button
      type="button"
      onClick={panel.toggle}
      aria-expanded={panel.on}
      aria-label={`List of ${panel.label.toLowerCase()}`}
      className={`tap inline-flex h-8 shrink-0 items-center gap-2 rounded-r2 border px-3 text-xs font-medium transition-colors duration-hover max-[599px]:w-9 max-[599px]:justify-center max-[599px]:px-0 ${panel.on ? 'border-sel bg-sel text-selink' : 'border-edge text-fg2 hover:text-fg'}`}
    >
      <List size={14} aria-hidden />
      <span className="max-[599px]:hidden">{panel.label}</span>
    </button>
  )
}

export function ListHead({ up, onUp, count }: { up: string; onUp: () => void; count: string }) {
  const close = useContext(ListClose)
  return (
    <div className="flex h-11 shrink-0 items-center gap-2 border-b border-line px-3">
      <button
        onClick={onUp}
        className="tap inline-flex h-8 items-center gap-2 rounded-r1 px-2 text-xs text-fg2 hover:bg-s2 hover:text-fg"
      >
        <ArrowLeft size={14} aria-hidden />
        {up}
      </button>
      <span className="ml-auto text-2xs text-fg3">{count}</span>
      {close && <DrawerClose onClose={close} label="Close the list" />}
    </div>
  )
}
