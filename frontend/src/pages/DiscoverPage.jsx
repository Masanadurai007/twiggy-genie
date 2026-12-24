import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import FilterSidebar from '../components/restaurants/FilterSidebar'
import RestaurantCard from '../components/restaurants/RestaurantCard'
import { ErrorBox, Skeletons } from '../components/common/Marks'
import { restaurants } from '../api/endpoints'
import { useAuth } from '../context/AuthContext'

const EMPTY = { cuisine: '', max_price: '', max_eta_minutes: '', min_rating: '', min_spice: '', max_spice: '', veg_only: false, include_closed: false }

export default function DiscoverPage() {
  const { user } = useAuth()
  const [f, setF] = useState(EMPTY)
  const [q, setQ] = useState('')
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const key = useMemo(() => JSON.stringify({ f, q }), [f, q])

  useEffect(() => {
    let alive = true
    setData(null); setErr(null)
    const t = setTimeout(() => {
      restaurants.search({ ...f, query: q, limit: 25 }).then((r) => alive && setData(r)).catch((e) => alive && setErr(e))
    }, 200)
    return () => { alive = false; clearTimeout(t) }
  }, [key]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div>
      <div className="row between wrap" style={{ marginBottom: 18 }}>
        <div><h1>Hungry in {user.city}?</h1><p className="muted">Only dishes that are safe for your diet and allergens are listed.</p></div>
        <Link className="btn primary" to="/">Ask Genie instead</Link>
      </div>
      <div className="discover">
        <FilterSidebar f={f} set={setF} reset={() => { setF(EMPTY); setQ('') }} />
        <section>
          <label className="field"><span className="sr-only">Search restaurants</span>
            <input className="input" placeholder="Search by restaurant name…" value={q} onChange={(e) => setQ(e.target.value)} /></label>
          <ErrorBox error={err} />
          {!data && !err && <Skeletons n={6} />}
          {data && data.count === 0 && (
            <div className="card"><h3>Nothing matches</h3><p className="muted" style={{ marginTop: 6 }}>{data.hint || 'Try relaxing a filter.'}</p></div>
          )}
          {data && data.count > 0 && <div className="grid-cards">{data.restaurants.map((r, i) => <RestaurantCard key={r.id} r={r} index={i} />)}</div>}
        </section>
      </div>
    </div>
  )
}
