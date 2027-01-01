import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { m, AnimatePresence } from 'motion/react'
import { X } from 'lucide-react'
import { ROOT, short, usePlaces, type Route } from '../data/data'
import type { Order } from '../data/list'
import {
  useFollow,
  followKey,
  normKey,
  forgetFollows,
  permission,
  askPermission,
  permissionLine,
  WHERE,
  type Permission,
} from './follow'
import { EASE, EASE_EXIT, EASE_LAND, T } from './motion'
import { NAME } from '../data/brand'
import type { Shade } from '../map/land'
import { Glide, SwitchLook } from '../components/glide'
import { Tabs, tabPanel } from '../components/ui'

/* Settings: a small sheet, not a page, in four groups so that each fits one screen: Display, Map, Notifications and Data. Saved in
   this browser only; nothing here changes the data. With storage blocked (a private window) every choice still works, for this visit. */

export type Prefs = {
  theme: 'dark' | 'light' | 'system'
  map: 'globe' | 'flat'
  /* what colours the land: each theatre's early warning, its attacks against their usual, or each country's standing danger (map/land.ts) */
  shade: Shade
  labels: number
  tz: 'utc' | 'local'
  motion: 'on' | 'reduced'
  /* single-key shortcuts (/ search, ? the Guide, F the wall's full screen); off for speech input and switch users (WCAG 2.1.4) */
  keys: 'on' | 'off'
  /* the order the theatres open in (data/list.ts) */
  order: Order
  units: 'nautical' | 'metric'
  /* where the app opens when its home address is opened: 'world', or a followed place's key (KESTREL_SPEC.md 8.12) */
  start: string
}
const DEFAULTS: Prefs = {
  theme: 'dark',
  map: 'globe',
  shade: 'warning',
  labels: 1,
  tz: 'utc',
  motion: 'on',
  keys: 'on',
  order: 'status',
  units: 'nautical',
  start: 'world',
}
const KEY = 'ww-prefs'
/* everything this app keeps in the browser starts with "ww-": these settings, the theme, the map layers, the last visit, the bell's
   read marks and recent searches */
const PREFIX = 'ww-'

function load(): Prefs {
  try {
    const p = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || '{}') }
    const t = localStorage.getItem('ww-theme') // the theme the inline script in index.html restores before first paint
    if (t === 'light' || t === 'dark' || t === 'system') p.theme = t
    if (p.order !== 'region') p.order = 'status' // it was kept as "closest" until December 2026
    if (!['warning', 'usual', 'danger'].includes(p.shade)) p.shade = DEFAULTS.shade
    return p
  } catch {
    return DEFAULTS
  }
}
function save(p: Prefs) {
  try {
    localStorage.setItem(KEY, JSON.stringify(p))
    localStorage.setItem('ww-theme', p.theme)
  } catch {
    /* private mode: the choice lasts this visit */
  }
}
/* -> how many items were removed, or null when storage cannot be read */
export function forgetAll(): number | null {
  try {
    const keys = Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i)).filter(
      (k): k is string => !!k && k.startsWith(PREFIX),
    )
    keys.forEach(k => localStorage.removeItem(k))
    return keys.length
  } catch {
    return null
  }
}
const systemDark = () => matchMedia('(prefers-color-scheme: dark)').matches
export const resolvedTheme = (p: Prefs): 'dark' | 'light' =>
  p.theme === 'system' ? (systemDark() ? 'dark' : 'light') : p.theme

/* theme: the theme in force, "System" resolved; it follows the device while the page is open (the rail's toggle and the map read it) */
type Ctx = { prefs: Prefs; set: (p: Partial<Prefs>) => void; theme: 'dark' | 'light' }
const PrefsCtx = createContext<Ctx>({ prefs: DEFAULTS, set: () => {}, theme: 'dark' })
export const usePrefs = () => useContext(PrefsCtx)

export function PrefsProvider({ children }: { children: React.ReactNode }) {
  const [prefs, setPrefs] = useState<Prefs>(load)
  const set = (p: Partial<Prefs>) =>
    setPrefs(old => {
      const n = { ...old, ...p }
      save(n)
      return n
    })
  const [sysDark, setSysDark] = useState(systemDark)
  useEffect(() => {
    const mq = matchMedia('(prefers-color-scheme: dark)'),
      f = () => setSysDark(mq.matches)
    f()
    mq.addEventListener('change', f)
    return () => mq.removeEventListener('change', f)
  }, [])
  const theme: 'dark' | 'light' = prefs.theme === 'system' ? (sysDark ? 'dark' : 'light') : prefs.theme
  useEffect(() => {
    const apply = () => {
      const t = theme,
        d = document as any,
        root = document.documentElement
      const go = () => {
        root.dataset.theme = t
        document.querySelector('meta[name=theme-color]')?.setAttribute('content', t === 'dark' ? '#080b11' : '#f2efe7')
      }
      if (
        root.dataset.theme !== t &&
        d.startViewTransition &&
        prefs.motion === 'on' &&
        !matchMedia('(prefers-reduced-motion: reduce)').matches
      )
        d.startViewTransition(go)
      else go()
      root.dataset.motion = prefs.motion
    }
    apply()
  }, [theme, prefs.motion])
  return <PrefsCtx.Provider value={{ prefs, set, theme }}>{children}</PrefsCtx.Provider>
}

/* "02:38 UTC" or "04:38 local" */
export function fmtTime(d: Date, tz: Prefs['tz']) {
  return tz === 'utc'
    ? `${d.toISOString().slice(11, 16)} UTC`
    : `${d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })} local`
}
export const reducedMotion = () =>
  document.documentElement.dataset.motion === 'reduced' || matchMedia('(prefers-reduced-motion: reduce)').matches
/* aircraft and sea figures: as the sources give them (feet, knots, nautical miles) or metric */
export const fmtAlt = (ft: number, u: Prefs['units']) =>
  u === 'metric'
    ? `${(Math.round((ft * 0.3048) / 50) * 50).toLocaleString('en')} m`
    : `${(Math.round(ft / 100) * 100).toLocaleString('en')} ft`
export const fmtSpeed = (kt: number, u: Prefs['units']) =>
  u === 'metric' ? `${Math.round(kt * 1.852)} km/h` : `${Math.round(kt)} kt`
export const fmtDist = (nm: number, u: Prefs['units']) =>
  u === 'metric' ? `${Math.round((nm * 1.852) / 10) * 10} km` : `${nm} nm`

/* keep Tab inside an open dialog, and give focus back to what opened it when it closes */
/* the last element focused outside a dialog: the opener, even when the dialog's own field has taken the focus by the time the
   effect below runs (the command menu's input focuses itself as it mounts) */
let opener: HTMLElement | null = null
if (typeof document !== 'undefined')
  document.addEventListener(
    'focusin',
    e => {
      const t = e.target as HTMLElement
      if (t instanceof HTMLElement && !t.closest('[role=dialog]')) opener = t
    },
    true,
  )
export function useDialogFocus(open: boolean, box: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    if (!open) return
    const now = document.activeElement as HTMLElement | null
    const back = now && now !== document.body && !box.current?.contains(now) ? now : opener
    const f = (e: KeyboardEvent) => {
      if (e.key !== 'Tab' || !box.current) return
      const els = Array.from(
        box.current.querySelectorAll<HTMLElement>(
          'button:not([disabled]), a[href], input, [tabindex]:not([tabindex="-1"])',
        ),
      ).filter(x => x.offsetParent !== null)
      if (!els.length) return
      const a = els[0],
        z = els[els.length - 1]
      if (e.shiftKey && document.activeElement === a) {
        e.preventDefault()
        z.focus()
      } else if (!e.shiftKey && document.activeElement === z) {
        e.preventDefault()
        a.focus()
      }
    }
    addEventListener('keydown', f)
    return () => {
      removeEventListener('keydown', f)
      if (back?.isConnected) back.focus()
    }
  }, [open])
}

type Group = 'display' | 'map' | 'notify' | 'data'
const GROUPS = [
  ['display', 'Display'],
  ['map', 'Map'],
  ['notify', 'Notifications'],
  ['data', 'Data'],
] as const

export function SettingsSheet({ open, onClose, go }: { open: boolean; onClose: () => void; go: (r: Route) => void }) {
  const { prefs, set } = usePrefs()
  const box = useRef<HTMLDivElement>(null),
    first = useRef<HTMLButtonElement>(null)
  const [cleared, setCleared] = useState<string | null>(null),
    [confirm, setConfirm] = useState(false),
    [group, setGroup] = useState<Group>('display')
  useEffect(() => {
    if (!open) return
    setCleared(null)
    setConfirm(false)
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
      }
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [open])
  useDialogFocus(open, box)
  useEffect(() => {
    if (open) requestAnimationFrame(() => first.current?.focus())
  }, [open])
  type Row = [string, string, keyof Prefs, [Prefs[keyof Prefs], string][]]
  const rows: Record<'display' | 'map', Row[]> = {
    display: [
      [
        'Theme',
        'Dark is the default. System follows your device.',
        'theme',
        [
          ['dark', 'Dark'],
          ['light', 'Light'],
          ['system', 'System'],
        ],
      ],
      [
        'Times',
        'Run times and dates.',
        'tz',
        [
          ['utc', 'UTC'],
          ['local', 'Your time'],
        ],
      ],
      [
        'Units',
        'Aircraft height and speed, and distances at sea.',
        'units',
        [
          ['nautical', 'ft, kt, nm'],
          ['metric', 'm, km/h, km'],
        ],
      ],
      [
        'Motion',
        'Panel slides, camera flights and number changes. Reduced is always on when your device asks for less motion.',
        'motion',
        [
          ['on', 'On'],
          ['reduced', 'Reduced'],
        ],
      ],
      [
        'Single-key shortcuts',
        "/ opens search, ? the Guide, [ ] and \\ World's panels, F full screen on the wall. Turn off if you use speech input. Ctrl or ⌘ K always opens search.",
        'keys',
        [
          ['on', 'On'],
          ['off', 'Off'],
        ],
      ],
      [
        'Theatre board',
        'The order the board opens in.',
        'order',
        [
          ['status', 'By status'],
          ['region', 'By region'],
        ],
      ],
    ],
    map: [
      [
        'Shape',
        'A globe at world view, or a flat map.',
        'map',
        [
          ['globe', 'Globe'],
          ['flat', 'Flat'],
        ],
      ],
      [
        'Labels',
        'Theatre, city and strait names.',
        'labels',
        [
          [0.9, 'Small'],
          [1, 'Medium'],
          [1.2, 'Large'],
        ],
      ],
    ],
  }
  const forget = () => {
    const n = forgetAll()
    forgetFollows()
    setConfirm(false)
    setCleared(
      n == null
        ? 'This browser does not let the page keep anything, so there is nothing to clear.'
        : n === 0
          ? 'There was nothing to clear.'
          : `Cleared ${n} ${n === 1 ? 'item' : 'items'}. The page now reloads with nothing remembered.`,
    )
    if (n) setTimeout(() => location.reload(), 1200)
  }
  return (
    <AnimatePresence>
      {open && (
        <m.div
          className="fixed inset-0 z-overlay flex items-end justify-center bg-black/40 backdrop-blur-[2px] sm:items-start sm:pt-[max(4dvh,calc(50dvh-360px))]"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: T.leave } }}
          transition={{ duration: T.hover }}
          onClick={onClose}
        >
          <m.div
            ref={box}
            role="dialog"
            aria-modal="true"
            aria-labelledby="set-h"
            onClick={e => e.stopPropagation()}
            initial={{ y: 24, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 16, opacity: 0, transition: { duration: T.leave, ease: EASE_EXIT } }}
            transition={{ duration: T.arrive, ease: EASE_LAND }}
            className="scroll-thin max-h-[92dvh] w-full max-w-[520px] overflow-y-auto rounded-t-r3 border border-line2 bg-s1 px-5 pt-4 shadow-[var(--shadow)] sm:rounded-r3"
            style={{ paddingBottom: 'max(20px, env(safe-area-inset-bottom))' }}
          >
            <div className="mb-1 flex items-center justify-between">
              <h2 id="set-h" className="text-md font-semibold">
                Settings
              </h2>
              <button
                ref={first}
                onClick={onClose}
                aria-label="Close settings"
                className="-mr-2 grid h-11 w-11 place-items-center rounded-r2 text-fg2 hover:bg-s2 hover:text-fg"
              >
                <X size={17} />
              </button>
            </div>
            <Tabs
              id="set"
              panel
              label="Settings"
              value={group}
              onChange={setGroup}
              tabs={GROUPS}
              className="-mx-5 border-b border-line !px-2"
            />
            <div {...tabPanel('set', group)} className="min-h-[56dvh] sm:min-h-[320px] [&>*:first-child]:border-t-0">
              {(group === 'display' || group === 'map') &&
                rows[group].map(([name, hint, k, opts]) => (
                  <div
                    key={k}
                    className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-line py-3"
                  >
                    <div className="min-w-[180px] flex-1">
                      <span id={`set-${k}`} className="block text-sm text-fg">
                        {name}
                      </span>
                      <span className="mt-0.5 block text-2xs leading-normal text-fg2">{hint}</span>
                    </div>
                    <span
                      className="relative inline-flex shrink-0 rounded-r2 border border-edge p-0.5 text-xs"
                      role="radiogroup"
                      aria-labelledby={`set-${k}`}
                      onKeyDown={e => {
                        const i = opts.findIndex(o => o[0] === prefs[k])
                        const to =
                          e.key === 'ArrowRight' || e.key === 'ArrowDown'
                            ? (i + 1) % opts.length
                            : e.key === 'ArrowLeft' || e.key === 'ArrowUp'
                              ? (i - 1 + opts.length) % opts.length
                              : null
                        if (to == null) return
                        e.preventDefault()
                        set({ [k]: opts[to][0] } as Partial<Prefs>)
                        e.currentTarget.querySelectorAll<HTMLElement>('[role=radio]')[to]?.focus()
                      }}
                    >
                      <Glide pill on={String(prefs[k])} className="inset-y-0.5 bg-s3" />
                      {opts.map(([v, label]) => (
                        <button
                          key={String(v)}
                          role="radio"
                          aria-checked={prefs[k] === v}
                          tabIndex={prefs[k] === v ? 0 : -1}
                          onClick={() => set({ [k]: v } as Partial<Prefs>)}
                          className={`relative min-h-9 pointer-coarse:min-h-11 rounded-r2 px-3 transition-colors duration-hover ${prefs[k] === v ? 'bg-s3 font-medium text-fg' : 'text-fg2 hover:text-fg'}`}
                        >
                          {label}
                        </button>
                      ))}
                    </span>
                  </div>
                ))}
              {group === 'notify' && (
                <div className="border-t border-line py-3">
                  <NotifySwitch />
                </div>
              )}
              {group === 'display' && (
                <>
                  <StartOn open={open} />
                  <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-line py-3">
                    <div className="min-w-[180px] flex-1">
                      <span className="block text-sm text-fg">Wall</span>
                      <span className="mt-0.5 block text-2xs leading-normal text-fg2">
                        World in large type for a spare screen, updating itself. Escape leaves it.
                      </span>
                    </div>
                    <a
                      href={new URL('wall/', ROOT).href}
                      onClick={e => {
                        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return
                        e.preventDefault()
                        onClose()
                        go({ v: 'wall' })
                      }}
                      className="lnk inline-flex min-h-9 pointer-coarse:min-h-11 items-center text-xs"
                    >
                      Open
                    </a>
                  </div>
                </>
              )}
              {group === 'data' && (
                <>
                  {/* the installed app has no Reload button of its own (proposal 33) */}
                  <div className="flex items-center justify-between gap-4 border-t border-line py-3">
                    <div className="min-w-0 flex-1">
                      <span className="block text-sm text-fg">Refresh</span>
                      <span className="mt-0.5 block text-2xs leading-normal text-fg2">
                        Load the latest run now. {NAME} also checks every few minutes.
                      </span>
                    </div>
                    <button
                      onClick={() => location.reload()}
                      className="min-h-9 pointer-coarse:min-h-11 rounded-r2 border border-edge px-3 text-xs text-fg hover:border-fg3"
                    >
                      Refresh
                    </button>
                  </div>
                  <div className="border-t border-line py-3">
                    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                      <div className="min-w-[180px] flex-1">
                        <span className="block text-sm text-fg">What this browser remembers</span>
                        <span className="mt-0.5 block text-2xs leading-normal text-fg2">
                          These settings, the places you follow and whether to notify, the map layers, your last visit,
                          the read marks on the bell and recent searches. They stay in this browser and are never sent
                          anywhere.
                        </span>
                      </div>
                      {confirm ? (
                        <span className="flex gap-2">
                          <button
                            onClick={() => setConfirm(false)}
                            className="min-h-9 rounded-r2 border border-edge px-3 text-xs text-fg2 hover:text-fg"
                          >
                            Keep
                          </button>
                          <button
                            onClick={forget}
                            className="min-h-9 rounded-r2 border border-sel bg-sel px-3 text-xs font-medium text-selink"
                          >
                            Clear it all
                          </button>
                        </span>
                      ) : (
                        <button
                          onClick={() => setConfirm(true)}
                          className="min-h-9 rounded-r2 border border-edge px-3 text-xs text-fg hover:border-fg3"
                        >
                          Clear
                        </button>
                      )}
                    </div>
                    <p role="status" className="mt-1 text-2xs text-fg2 empty:hidden">
                      {cleared || ''}
                    </p>
                  </div>
                </>
              )}
            </div>
          </m.div>
        </m.div>
      )}
    </AnimatePresence>
  )
}

/* Start on: World, or one of the followed places; a place no longer followed falls back to World */
function StartOn({ open }: { open: boolean }) {
  const { prefs, set } = usePrefs()
  const { keys } = useFollow()
  const places = usePlaces(open && keys.length > 0).data
  const names = Object.fromEntries((places?.places || []).map(p => [followKey(p.k, p.id), p.n]))
  const start = normKey(prefs.start),
    value = keys.includes(start) ? start : 'world'
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-line py-3">
      <div className="min-w-[180px] flex-1">
        <label htmlFor="set-start" className="block text-sm text-fg">
          Start on
        </label>
        <span className="mt-0.5 block text-2xs leading-normal text-fg2">
          {keys.length
            ? `Where ${NAME} opens from its home address: World, or a place you follow.`
            : `Follow a place and ${NAME} can open on it.`}
        </span>
      </div>
      <select
        id="set-start"
        value={value}
        disabled={!keys.length}
        onChange={e => set({ start: e.target.value })}
        className="min-h-9 pointer-coarse:min-h-11 max-w-[220px] rounded-r2 border border-edge bg-s1 px-2 text-xs text-fg disabled:text-fg3"
      >
        <option value="world">World</option>
        {keys.map(k => (
          <option key={k} value={k}>
            {names[k] || k.slice(2)}
          </option>
        ))}
      </select>
    </div>
  )
}

/* "Notify me": a switch, in settings and on the first follow. The browser is asked for permission only from a press on it. */
export function NotifySwitch({ compact = false }: { compact?: boolean }) {
  const { notify, setNotify, keys: ids, failed } = useFollow()
  const [perm, setPerm] = useState<Permission>(permission)
  const [busy, setBusy] = useState(false)
  const on = notify && perm === 'granted'
  /* phones and browsers without notifications: the switch is off and cannot be turned on */
  const cannot = perm === 'phone' || perm === 'unsupported'
  const flip = async () => {
    if (on) {
      setNotify(false)
      return
    }
    if (cannot || perm === 'denied') {
      setPerm(permission())
      return
    }
    setBusy(true)
    const p = perm === 'granted' ? 'granted' : await askPermission()
    setBusy(false)
    setPerm(p)
    setNotify(p === 'granted')
  }
  const line = permissionLine(perm, failed && !cannot)
  return (
    <div>
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0 flex-1">
          <span id="notify-h" className="block text-sm text-fg">
            Notify me
          </span>
          {!compact && (
            <span className="mt-0.5 block text-2xs leading-normal text-fg2">
              When a place you follow rises to Watch or above, what is happening there changes, or a tripwire turns on
              there.{' '}
              {ids.length
                ? `You follow ${ids.length} ${ids.length === 1 ? 'place' : 'places'}.`
                : "Follow a place with the Follow button on its page, or the pin on a theatre's row."}
            </span>
          )}
        </div>
        <button
          role="switch"
          aria-checked={on}
          aria-labelledby="notify-h"
          aria-describedby={line ? 'notify-why' : undefined}
          onClick={flip}
          disabled={busy || cannot}
          className="relative shrink-0 rounded-full after:absolute after:-inset-2 after:content-['']"
        >
          <SwitchLook on={on} />
        </button>
      </div>
      {!cannot && <p className="mt-1 text-2xs leading-normal text-fg2">{WHERE} A closed page cannot notify.</p>}
      {line && (
        <p id="notify-why" role="status" className="mt-1 text-2xs leading-normal text-fg">
          {line}
        </p>
      )}
    </div>
  )
}

/* The first follow in this browser: what following does, and the notify switch, once */
export function FollowPrompt({ names }: { names: Record<string, string> }) {
  const [id, setId] = useState<string | null>(null)
  const { keys: ids } = useFollow()
  const [given, setGiven] = useState('')
  /* the control that followed (the pin or the Follow button) gets the focus back when the prompt closes */
  const pin = useRef<HTMLElement | null>(null)
  useEffect(() => {
    const f = (e: Event) => {
      pin.current = document.activeElement as HTMLElement | null
      const d = (e as CustomEvent<{ id: string; name?: string }>).detail
      setGiven(d.name || '')
      setId(d.id)
    }
    addEventListener('ww-followed', f)
    return () => removeEventListener('ww-followed', f)
  }, [])
  const box = useRef<HTMLDivElement>(null)
  /* the pressed control may have been drawn anew since: found again by its place */
  const close = () => {
    const p = pin.current,
      at = id
    setId(null)
    requestAnimationFrame(() => {
      const el = p?.isConnected ? p : document.querySelector<HTMLElement>(`[data-follow="${at}"]`)
      el?.focus()
    })
  }
  useEffect(() => {
    if (!id) return
    requestAnimationFrame(() =>
      box.current?.querySelector<HTMLElement>('[role=switch]:not([disabled]), button')?.focus(),
    )
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        close()
      }
    }
    addEventListener('keydown', k, true)
    return () => removeEventListener('keydown', k, true)
  }, [id])
  const name = id ? given || names[id] || '' : ''
  return (
    <AnimatePresence>
      {id && (
        <m.div
          ref={box}
          role="dialog"
          aria-labelledby="follow-h"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: T.leave, ease: EASE }}
          className="fixed bottom-[84px] left-1/2 z-overlay w-[min(420px,calc(100vw-24px))] -translate-x-1/2 rounded-r3 border border-line2 bg-s1 px-4 pb-3 pt-3 shadow-[var(--shadow)] min-[900px]:bottom-6"
        >
          <div className="flex items-start justify-between gap-3">
            <h2 id="follow-h" className="text-sm font-medium text-fg">
              Following {name ? short(name) : `${ids.length} ${ids.length === 1 ? 'place' : 'places'}`}
            </h2>
            <button
              onClick={close}
              aria-label="Close"
              className="-mr-2 -mt-1 grid h-9 w-9 place-items-center rounded-r2 text-fg2 hover:bg-s2 hover:text-fg"
            >
              <X size={15} />
            </button>
          </div>
          <p className="mb-2 mt-0.5 text-xs leading-normal text-fg2">
            {id && !/^[cls]:/.test(id)
              ? 'It has a bookmark in the list of theatres, in this browser only. '
              : 'It is kept in this browser only, and you can start on it from Settings. '}
            {id?.startsWith('s:')
              ? 'You can also be notified when a tripwire turns on there.'
              : 'You can also be notified when its early warning or standing danger rises to Watch or above, what is happening there changes, or a tripwire turns on there.'}
          </p>
          <NotifySwitch compact />
        </m.div>
      )}
    </AnimatePresence>
  )
}
