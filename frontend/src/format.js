export const RISK_LABELS = ['Low', 'Moderate', 'High', 'Severe', 'No Travel']
export const RISK_COLORS = ['#159b78', '#deb14d', '#ed8a45', '#de5e54', '#903e69']
export const ROUTE_COLORS = ['#5278bc', '#168365', '#8162aa']
export const UNKNOWN = '#727e87'

export const riskLabel = value => RISK_LABELS[value] ?? 'Unknown'
export const riskColor = value => RISK_COLORS[value] ?? UNKNOWN
export const miles = value => new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 }).format(value)
export const localTime = (value, withDate = false) => new Intl.DateTimeFormat('en-US', {
  ...(withDate ? { month: 'short', day: 'numeric' } : {}),
  hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
}).format(new Date(value))

export function duration(seconds) {
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  return hours ? `${hours}h ${minutes % 60}m` : `${minutes}m`
}

export function localInput(date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}
