import { Link } from 'react-router-dom'
import { eta, rupees } from '../../utils/format'

const HUES = { 'South Indian': ['#ff8a3d', '#ffb020'], 'North Indian': ['#ff6b66', '#ffb020'], Chinese: ['#9b7bff', '#e4b8ff'], Biryani: ['#ffb020', '#8a3b12'],
  'Street Food': ['#5cf2b0', '#1f8f6a'], Healthy: ['#5cf2b0', '#2a8f5a'], Seafood: ['#6fb7ff', '#3a1f8f'], Desserts: ['#ff9ad0', '#9b7bff'] }

export default function RestaurantCard({ r, index = 0 }) {
  const [a, b] = HUES[r.cuisine] || ['#3a2f66', '#24193f']
  const closed = !r.is_open
  return (
    <article className={'card rest rise' + (closed ? ' closed' : '')} style={{ '--d': `${Math.min(index, 12) * 0.04}s` }}>
      <div className="rest-hero" style={{ background: `linear-gradient(120deg, ${a}, ${b})` }} aria-hidden="true" />
      <div className="rest-body">
        <div className="row between top"><h3>{r.name}</h3><b style={{ color: 'var(--saffron)' }}>★ {r.rating}</b></div>
        <div className="muted small">{r.cuisine} · {'₹'.repeat(r.price_band)} · {r.distance_km} km</div>
        {r.description_flagged && <span className="pill violet" title="Instruction-like text was removed from this description">text sanitised</span>}
        {r.matching_dishes?.length > 0 && <div className="muted small">Try: {r.matching_dishes.slice(0, 2).map((d) => `${d.name} ${rupees(d.price)}`).join(' · ')}</div>}
        <div className="row between">
          <span className="pill mono">{eta(r.eta_minutes)}</span>
          {closed ? <span className="pill chili">Closed · {r.open_hours}</span>
            : <Link className="btn small primary" to={`/restaurant/${r.id}`}>View menu</Link>}
        </div>
      </div>
    </article>
  )
}
