/* The controls every page is built from (docs/DESIGN.md, "Controls"). One height: 32 px with a mouse, 44 px on a phone or any touch
   screen. One corner. Three weights of look, so that a row of them has one thing to see first:

   main   solid ink. The one action a view is there for.
   quiet  a tint of the ink (--fill): a second button, a menu, a chip. What is chosen takes .chosen (styles.css).
   field  an edge, and the only thing that has one: where something is typed.

   They are classes, so that a button, a link of the app (Lnk) and a link that leaves it can all take one. */
import type { InputHTMLAttributes, ReactNode } from 'react'
import { ChevronDown, Search } from 'lucide-react'

const TALL = 'h-8 max-[899px]:h-11 pointer-coarse:h-11'
const WORDS = `tap inline-flex ${TALL} shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-r2 px-3 text-xs transition-colors duration-hover`
const QUIET = 'bg-fill text-fg2 hover:bg-fill2 hover:text-fg'

export const BTN = {
  main: `${WORDS} bg-sel font-medium text-selink`,
  quiet: `${WORDS} bg-fill text-fg hover:bg-fill2`,
  /* the same in a phone's bar at the top, where each takes a finger's width and no frame */
  bar: 'relative grid h-11 w-11 shrink-0 place-items-center rounded-r2 text-fg2',
  /* an arrow to the one before or after, 28 px, in the head of a card or a panel */
  step: 'tap grid h-7 w-7 shrink-0 place-items-center rounded-r2 bg-fill text-fg2 transition-colors duration-hover hover:bg-fill2 hover:text-fg',
  /* an icon alone: no ground of its own until the pointer is on it */
  icon: 'tap grid h-8 w-8 shrink-0 place-items-center rounded-r2 text-fg2 transition-colors duration-hover hover:bg-fill2 hover:text-fg',
} as const

/* a chip: a button that filters, and stays down while it does. sm is 28 px, inside a card; tall grows on a phone as the menus beside
   it do; md keeps its 32 px there, where many stand in a row, and .tap gives each the finger's height */
const CHIP = { sm: 'h-7 px-2 text-2xs', md: 'h-8 px-3 text-xs', tall: `${TALL} px-3 text-xs` }
export const chip = (on: boolean, size: keyof typeof CHIP = 'md') =>
  `tap inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-r2 transition-colors duration-hover ${CHIP[size]} ${on ? 'chosen font-medium' : QUIET}`

/* where something is typed */
export function Field({
  label,
  icon: Icon = Search,
  small = false,
  className = '',
  ...input
}: {
  /* read by a screen reader; the words inside the field are its placeholder */
  label: string
  icon?: typeof Search
  /* 28 px, in the head of a panel */
  small?: boolean
  className?: string
} & Omit<InputHTMLAttributes<HTMLInputElement>, 'className'>) {
  return (
    <label
      className={`flex ${small ? 'h-7 px-2 max-[899px]:h-11' : `${TALL} px-3`} min-w-0 items-center gap-2 rounded-r2 border border-edge bg-s1 transition-colors duration-hover focus-within:border-sel ${className}`}
    >
      <Icon size={14} className="shrink-0 text-fg3" aria-hidden />
      <input
        {...input}
        aria-label={label}
        className="w-full min-w-0 bg-transparent text-xs text-fg outline-none placeholder:text-fg3"
      />
    </label>
  )
}

/* A menu: the browser's own list, under a button that looks like the others. on: it holds something other than its usual choice */
export function Select({
  label,
  value,
  onChange,
  on = false,
  disabled,
  icon: Icon,
  className = '',
  children,
}: {
  label: string
  value: string
  onChange: (v: string) => void
  on?: boolean
  disabled?: boolean
  icon?: typeof Search
  className?: string
  children: ReactNode
}) {
  return (
    <span className={`relative inline-flex min-w-0 ${className}`}>
      {Icon && (
        <Icon
          size={14}
          aria-hidden
          className="pointer-events-none absolute inset-y-0 left-3 z-raised my-auto text-fg2"
        />
      )}
      <select
        aria-label={label}
        disabled={disabled}
        value={value}
        onChange={e => onChange(e.target.value)}
        className={`${TALL} w-full min-w-0 cursor-pointer appearance-none truncate rounded-r2 pr-8 text-xs transition-colors duration-hover [&>option]:bg-s1 [&>option]:text-fg ${Icon ? 'pl-8' : 'pl-3'} ${on ? 'chosen font-medium' : QUIET}`}
      >
        {children}
      </select>
      <ChevronDown size={14} aria-hidden className="pointer-events-none absolute inset-y-0 right-3 my-auto text-fg2" />
    </span>
  )
}

/* The head of a page (Places, Signals, Satellite, Record, the Guide), so that every one starts at the same place: its name, what it is
   seen by (a switch), and at the right what acts on the whole page. What acts on one part stands on that part. */
export function PageTop({
  title,
  children,
  tools,
  lead,
}: {
  title: string
  children?: ReactNode
  tools?: ReactNode
  /* the page's sentence (Opening) */
  lead?: ReactNode
}) {
  return (
    <header className="shrink-0">
      <div className="flex min-h-8 flex-wrap items-center gap-x-5 gap-y-2">
        <h1 className="text-xl font-semibold leading-none tracking-tighter max-[899px]:text-lg">{title}</h1>
        {children}
        {tools && (
          <div className="ml-auto flex min-w-0 flex-wrap items-center justify-end gap-2 max-[599px]:w-full">
            {tools}
          </div>
        )}
      </div>
      {lead && <div className="mt-2">{lead}</div>}
    </header>
  )
}
/* the room round a page: its left edge is the wordmark's, its right edge the header's last word's */
export const PAGE = 'px-5 pt-4 max-[899px]:px-3 max-[899px]:pt-3'
