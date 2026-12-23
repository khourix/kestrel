/* a figure with its sign, rounded first and signed after, so what rounds to nothing prints as 0.0 and never as −0.0 */
export const signed = (x: number, digits = 1) => {
  const r = Number(x.toFixed(digits))
  return (r > 0 ? '+' : r < 0 ? '−' : '') + Math.abs(r).toFixed(digits)
}
