import { trouble } from '../data/trouble'

/* The sources that reported a problem at the last run, each in plain words, with what the source sent back folded away. */
export function Troubles({
  sources,
  className = '',
}: {
  sources: { source: string; why: string }[]
  className?: string
}) {
  return (
    <ul className={className}>
      {sources.map((s, i) => {
        const t = trouble(s)
        return (
          <li key={i} className="border-t border-line py-2 text-xs leading-normal first:border-0">
            <b className="font-medium text-fg">{t.name}</b>
            <span className="block text-fg2">
              {t.says}
              {t.instead && ` ${t.instead}`}
            </span>
            <details className="text-2xs text-fg3">
              <summary className="tap w-fit cursor-pointer">What it sent back</summary>
              <code className="mt-1 block font-mono text-2xs [overflow-wrap:anywhere]">{t.raw}</code>
            </details>
          </li>
        )
      })}
    </ul>
  )
}
