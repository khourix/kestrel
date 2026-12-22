/* The list beside an open country or sea lane, on a wide screen: the countries in World's order with this one's neighbours first, or
   the 16 sea lanes by name. A theatre keeps the list of theatres (board.tsx, Switcher) and a site its theatre's sites (ground.tsx).
   ↑ ↓ step through it, each in place of the last, so Back still leaves the list in one step. */
import { useMemo } from 'react'
import { ArrowLeft } from 'lucide-react'
import { chanceWord, useCountry, usePlaces, type PlaceRow, type Route } from '../data/data'
import { LevelChip, NowMark } from '../components/ui'
import { Keys, useArrowKeys } from '../components/pane'

type Go = (r: Route, replace?: boolean) => void
const byDanger = (a: PlaceRow, b: PlaceRow) =>
  (b.ch ?? -1) - (a.ch ?? -1) || (b.sc ?? -1) - (a.sc ?? -1) || a.n.localeCompare(b.n)

export function CountryList({ id, go }: { id: string; go: Go }) {
  const places = usePlaces().data?.places
  const near = useCountry(id).data?.neighbours
  const [next, rest] = useMemo(() => {
    const all = (places ?? []).filter(p => p.k === 'c').sort(byDanger)
    const ids = new Set(near?.map(n => n.id))
    const here = all.filter(p => p.id === id)
    return [[...here, ...all.filter(p => ids.has(p.id))], all.filter(p => p.id !== id && !ids.has(p.id))]
  }, [places, near, id])
  return (
    <PlaceList
      label="Countries"
      count={`${next.length + rest.length || ''} countries`}
      groups={[
        [next.length > 1 ? 'This country and its neighbours' : 'This country', next],
        ['Every other country, highest danger first', rest],
      ]}
      sel={id}
      open={p => ({ v: 'country', id: p.id })}
      go={go}
    />
  )
}

export function LaneList({ id, go }: { id: string; go: Go }) {
  const places = usePlaces().data?.places
  const lanes = useMemo(() => (places ?? []).filter(p => p.k === 'l').sort((a, b) => a.n.localeCompare(b.n)), [places])
  return (
    <PlaceList
      label="Sea lanes"
      count={`${lanes.length || ''} sea lanes`}
      groups={[[null, lanes]]}
      sel={id}
      open={p => ({ v: 'lane', id: p.id })}
      go={go}
    />
  )
}

function PlaceList({
  label,
  count,
  groups,
  sel,
  open,
  go,
}: {
  label: string
  count: string
  groups: [string | null, PlaceRow[]][]
  sel: string
  open: (p: PlaceRow) => Route
  go: Go
}) {
  const rows = groups.flatMap(g => g[1]),
    at = rows.findIndex(p => p.id === sel)
  useArrowKeys(
    rows.length > 1,
    () => at > 0 && go(open(rows[at - 1]), true),
    () => at < rows.length - 1 && go(open(rows[at + 1]), true),
    'y',
  )
  return (
    <nav aria-label={label} className="flex h-full min-h-0 flex-col">
      <div className="flex h-11 shrink-0 items-center gap-2 border-b border-line px-3">
        <button
          onClick={() => go({ v: 'brief' })}
          className="tap inline-flex h-8 items-center gap-2 rounded-r1 px-2 text-xs text-fg2 hover:bg-s2 hover:text-fg"
        >
          <ArrowLeft size={14} aria-hidden />
          World
        </button>
        <span className="ml-auto text-2xs text-fg3">{count}</span>
      </div>
      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
        {groups.map(
          ([head, list], i) =>
            list.length > 0 && (
              <section key={i} aria-label={head ?? label}>
                {head && (
                  <h2 className="border-b border-line bg-s2 px-3 py-1 text-2xs leading-snug text-fg3">{head}</h2>
                )}
                <ul>
                  {list.map(p => {
                    const on = p.id === sel
                    return (
                      <li key={p.id} data-row={`${p.k}:${p.id}`} className="border-b border-line">
                        <button
                          onClick={() => go(open(p))}
                          aria-current={on ? 'true' : undefined}
                          ref={el => {
                            if (on && el) el.scrollIntoView({ block: 'nearest' })
                          }}
                          className={`relative flex min-h-[34px] w-full items-center gap-2 px-3 py-1 text-left text-xs leading-tight transition-colors duration-hover pointer-coarse:min-h-11 ${on ? 'bg-s3 font-medium text-fg' : 'text-fg hover:bg-s2'}`}
                        >
                          {on && <i className="absolute inset-y-0 left-0 w-[2px] bg-sel" aria-hidden />}
                          <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">
                            {p.n}
                            {p.now && (
                              <span className="ml-2 inline-block align-middle">
                                <NowMark now={p.now} word={false} />
                              </span>
                            )}
                          </span>
                          {p.lv && p.ch != null && (
                            <span className="shrink-0" title={`Standing danger ${chanceWord(p.ch)}`}>
                              <LevelChip level={p.lv} chance={p.ch} plain word={false} />
                            </span>
                          )}
                        </button>
                      </li>
                    )
                  })}
                </ul>
              </section>
            ),
        )}
      </div>
      <div className="flex h-9 shrink-0 items-center border-t border-line px-3">
        <Keys items={[[['↑', '↓'], label === 'Countries' ? 'next country' : 'next sea lane']]} />
      </div>
    </nav>
  )
}
