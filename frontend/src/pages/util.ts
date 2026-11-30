const pad = (n: number) => String(n).padStart(2, '0')

/** First and last day (YYYY-MM-DD) of `month` shifted by `offset` months. */
export function monthRange(month: string, offset = 0) {
  const [y, m] = month.split('-').map(Number)
  const start = new Date(Date.UTC(y, m - 1 + offset, 1))
  const end = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0))
  const fmt = (d: Date) => `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`
  return { from: fmt(start), to: fmt(end) }
}

export const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
