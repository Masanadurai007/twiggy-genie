import { useState } from 'react'
import { useCart } from '../../context/CartContext'
import { eta, rupees } from '../../utils/format'
import { dishImage } from '../../utils/foodImages'
import { VegMark } from '../common/Marks'

export default function CartPanel() {
  const { cart, add } = useCart()
  const [err, setErr] = useState('')
  const change = async (item, qty) => {
    setErr('')
    try { await add({ dish_id: item.dish_id, quantity: qty, mode: 'set' }) } catch (e) { setErr(e.message) }
  }
  const items = cart?.items || []
  const pct = cart && cart.budget ? Math.min(100, (cart.total / cart.budget) * 100) : 0
  return (
    <section className="card" aria-label="Your cart">
      <div className="row between"><h3>Live cart</h3>{cart?.restaurant && <span className="pill">{cart.restaurant.name}</span>}</div>
      {!items.length ? <p className="muted" style={{ marginTop: 10 }}>Empty. Ask Genie for something to eat.</p> : (
        <>
          {items.map((i) => (
            <div className="cart-line" key={i.dish_id}>
              <img className="food-thumb sm" src={dishImage(i.name)} alt="" loading="lazy" />
              <VegMark type={i.veg_type} />
              <div className="grow"><b>{i.name}</b><div className="muted small">{rupees(i.unit_price)} each</div></div>
              <div className="stepper">
                <button aria-label={`One less ${i.name}`} onClick={() => change(i, i.quantity - 1)}>−</button>
                <span className="mono">{i.quantity}</span>
                <button aria-label={`One more ${i.name}`} onClick={() => change(i, i.quantity + 1)}>+</button>
              </div>
              <b>{rupees(i.line_total)}</b>
            </div>
          ))}
          {err && <div className="error-box" role="alert">{err}</div>}
          <div className="line"><span className="muted">ETA</span><b>{eta(cart.eta_minutes)}</b></div>
          <div className="line"><span className="muted">Total / budget</span><b>{rupees(cart.total)} / {rupees(cart.budget)}</b></div>
          <div className="meter"><div style={{ width: `${pct}%`, background: cart.over_budget ? 'var(--chili)' : 'var(--mint)' }} /></div>
          {cart.warnings?.map((w) => <div key={w} className="pill violet" style={{ marginTop: 10, whiteSpace: 'normal' }}>{w}</div>)}
        </>
      )}
    </section>
  )
}
