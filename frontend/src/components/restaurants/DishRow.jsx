import { useState } from 'react'
import { useCart } from '../../context/CartContext'
import { eta, rupees } from '../../utils/format'
import { dishImage } from '../../utils/foodImages'
import { Spice, VegMark } from '../common/Marks'

export default function DishRow({ d, cuisine = '', restaurantOpen, index = 0 }) {
  const { add, cart } = useCart()
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const inCart = cart?.items?.find((i) => i.dish_id === d.id)?.quantity || 0
  const blocked = !d.safe_for_you

  const doAdd = async (replace = false) => {
    setBusy(true); setMsg(null)
    try { await add({ dish_id: d.id, quantity: 1, mode: 'add', replace_cart: replace }) }
    catch (e) {
      if (e.code === 'different_restaurant') setMsg({ text: e.message, replace: true })
      else setMsg({ text: e.message })
    } finally { setBusy(false) }
  }
  return (
    <div className={'card dish rise' + (blocked ? ' blocked' : '')} style={{ '--d': `${Math.min(index, 14) * 0.03}s` }}>
      <div className="row wrap">
        <img className="food-thumb" src={dishImage(d.name, cuisine)} alt="" loading="lazy" />
        <VegMark type={d.veg_type} />
        <div className="grow">
          <b>{d.name}</b>
          <div className="muted small row wrap" style={{ gap: 8, marginTop: 3 }}>
            <Spice level={d.spice_level} /><span>{eta(d.eta_minutes)}</span>
            {d.jain_friendly && <span className="pill mint">Jain</span>}
            {d.allergens.map((a) => <span className="pill" key={a}>{a.replace('_', ' ')}</span>)}
          </div>
          {blocked && <div className="pill chili" style={{ marginTop: 6, whiteSpace: 'normal' }}>Blocked for you: {d.blocked_reasons?.[0]}</div>}
        </div>
        <b>{rupees(d.price)}</b>
        <button className="btn small primary" disabled={blocked || !restaurantOpen || busy} onClick={() => doAdd(false)}>
          {blocked ? 'Unavailable' : inCart ? `Add (${inCart})` : 'Add'}
        </button>
      </div>
      {msg && (
        <div className="error-box" style={{ marginTop: 10, marginBottom: 0 }} role="alert">{msg.text}
          {msg.replace && <button className="btn small" style={{ marginLeft: 10 }} onClick={() => doAdd(true)}>Start a new cart</button>}
        </div>
      )}
    </div>
  )
}
