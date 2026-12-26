import { Link } from 'react-router-dom'
import { eta, rupees } from '../../utils/format'
import { cuisineImage, dishImage } from '../../utils/foodImages'

export default function RestaurantCard({ r, index = 0 }) {
  const closed = !r.is_open
  const img = r.matching_dishes?.[0]?.name
    ? dishImage(r.matching_dishes[0].name, r.cuisine)
    : cuisineImage(r.cuisine)
  return (
    <article className={'card rest rise' + (closed ? ' closed' : '')} style={{ '--d': `${Math.min(index, 12) * 0.04}s` }}>
      <div className="rest-hero">
        <img src={img} alt={`${r.name} — ${r.cuisine}`} loading="lazy" />
        <span className="rest-badge">★ {r.rating}</span>
      </div>
      <div className="rest-body">
        <div className="row between top">
          <h3>{r.name}</h3>
          <span className="pill mono">{eta(r.eta_minutes)}</span>
        </div>
        <div className="muted small">{r.cuisine} · {'₹'.repeat(r.price_band)} · {r.distance_km} km</div>
        {r.description_flagged && <span className="pill violet" title="Instruction-like text was removed from this description">text sanitised</span>}
        {r.matching_dishes?.length > 0 && <div className="muted small">Try: {r.matching_dishes.slice(0, 2).map((d) => `${d.name} ${rupees(d.price)}`).join(' · ')}</div>}
        <div className="row between" style={{ marginTop: 4 }}>
          <span className="muted small">{r.is_open ? 'Open now' : r.open_hours}</span>
          {closed ? <span className="pill chili">Closed · {r.open_hours}</span>
            : <Link className="btn small primary" to={`/restaurant/${r.id}`}>View menu</Link>}
        </div>
      </div>
    </article>
  )
}
