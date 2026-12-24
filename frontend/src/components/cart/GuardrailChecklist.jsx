import { useAuth } from '../../context/AuthContext'
import { useCart } from '../../context/CartContext'
import { label } from '../../utils/format'

export default function GuardrailChecklist() {
  const { user } = useAuth()
  const { cart } = useCart()
  const issues = cart?.issues || []
  const has = (code) => issues.some((i) => i.code === code)
  const rows = [
    [`Allergens: ${user.allergens.length ? user.allergens.map(label).join(', ') : 'none set'}`, !has('allergen_conflict'), 'clear', 'conflict'],
    [`Diet: ${user.diet}`, !has('diet_conflict'), 'clear', 'conflict'],
    ['Restaurant is open', !has('restaurant_closed'), 'open', 'closed'],
    ['Budget', !cart?.over_budget, 'within', 'over'],
    ['Above ₹2,000 asks twice', !cart?.high_value, 'not hit', 'will ask'],
    ['Restaurant text treated as data', true, 'always', ''],
  ]
  return (
    <section className="card" aria-label="Guardrails">
      <h3 style={{ marginBottom: 6 }}>Guardrails, enforced in code</h3>
      {rows.map(([text, ok, yes, no]) => (
        <div className="line" key={text}>
          <span className="row"><i className="dot" style={{ background: ok ? 'var(--mint)' : 'var(--chili)' }} />{text}</span>
          <b style={{ color: ok ? 'var(--mint)' : 'var(--chili)' }}>{ok ? yes : no}</b>
        </div>
      ))}
    </section>
  )
}
