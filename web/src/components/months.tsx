/* Attacks each month, small: one bar a month, oldest first, each theatre on its own scale, so it shows a shape and never compares two
   places. The last three months take the colour of a theatre that is not steady. The figures are in the row beside it, so the drawing is
   hidden from a screen reader. */
export function MonthsSpark({
  months,
  color,
  className = '',
}: {
  months?: (number | null)[]
  /* of the last three months; none on a steady theatre */
  color?: string
  className?: string
}) {
  const most = Math.max(1, ...(months ?? []).map(v => v ?? 0))
  return (
    <span aria-hidden data-months className={`flex min-w-0 items-end gap-px ${className}`}>
      {(months ?? []).map((v, i, all) => {
        const late = !!color && i >= all.length - 3
        return (
          <i
            key={i}
            className={`min-h-px min-w-0 flex-1 ${late ? '' : 'bg-edge opacity-75'}`}
            style={{ height: v == null ? 0 : `${(v / most) * 100}%`, background: late ? color : undefined }}
          />
        )
      })}
    </span>
  )
}
