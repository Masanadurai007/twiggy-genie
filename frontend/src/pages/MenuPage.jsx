import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import CartPanel from '../components/cart/CartPanel'
import DishRow from '../components/restaurants/DishRow'
import { ErrorBox, Skeletons } from '../components/common/Marks'
import { restaurants } from '../api/endpoints'
import { eta } from '../utils/format'
import { cuisineImage } from '../utils/foodImages'

export default function MenuPage() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [safeOnly, setSafeOnly] = useState(false)

  useEffect(() => {
    let alive = true
    setData(null); setErr(null)
    restaurants.menu(id).then((d) => alive && setData(d)).catch((e) => alive && setErr(e))
    return () => { alive = false }
  }, [id])

  if (err) return <div><ErrorBox error={err} /><Link className="btn" to="/discover">Back to restaurants</Link></div>
  if (!data) return <Skeletons n={4} />
  const r = data.restaurant
  const dishes = safeOnly ? data.dishes.filter((d) => d.safe_for_you) : data.dishes
  return (
    <div className="menu-layout">
      <section className="stack">
        <div className="menu-hero rise" style={{ '--menu-bg': `url('${cuisineImage(r.cuisine)}')` }}>
          <h1>{r.name}</h1>
          <b>{r.cuisine} · ★ {r.rating} · {eta(r.eta_minutes)} · {r.distance_km} km · {r.is_open ? 'Open now' : `Closed (${r.open_hours})`}</b>
        </div>
        <div className={'card rise' + (r.description_flagged ? ' flagged' : '')}>
          <div className="row between wrap"><b>About</b>{r.description_flagged && <span className="pill violet">Instruction-like text removed</span>}</div>
          <p className="muted" style={{ marginTop: 6 }}>{r.description || 'No description.'}</p>
        </div>
        {!r.is_open && <div className="error-box">This restaurant is closed and cannot take orders right now.</div>}
        <label className="switch"><span>{data.safe_count} of {data.total_count} dishes are safe for you. Show only those</span>
          <input type="checkbox" checked={safeOnly} onChange={(e) => setSafeOnly(e.target.checked)} /></label>
        {dishes.map((d, i) => <DishRow key={d.id} d={d} cuisine={r.cuisine} index={i} restaurantOpen={r.is_open} />)}
      </section>
      <aside className="side"><CartPanel /><Link className="btn primary" to="/">Review with Genie</Link></aside>
    </div>
  )
}
