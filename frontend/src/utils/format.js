export const rupees = (n) => '₹' + Number(n || 0).toLocaleString('en-IN')
export const eta = (m) => (m == null ? '—' : m >= 120 ? `${Math.round(m / 60)} h` : `${m} min`)
export const label = (s) => (s || '').replace(/_/g, ' ')
export function clock(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
