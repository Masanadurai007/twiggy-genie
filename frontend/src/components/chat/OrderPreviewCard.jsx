import { useCountdown } from '../../hooks/useCountdown'
import { eta, rupees } from '../../utils/format'

export default function OrderPreviewCard({ preview, active, busy, onYes, onEdit }) {
  const left = useCountdown(preview.expires_at)
  const expired = left === 0
  const pct = Math.min(100, (left / preview.expires_in_seconds) * 100)
  const usable = active && !expired
  return (
    <div className="card preview rise" style={{ borderColor: usable ? 'var(--saffron)' : 'var(--line)' }}>
      <div className="row between">
        <h3>Order preview</h3>
        <span className="pill mono" style={{ color: 'var(--saffron)' }}>{preview.confirmation_id}</span>
      </div>
      <div className="muted" style={{ margin: '4px 0 8px' }}>{preview.restaurant.name} · {eta(preview.eta_minutes)}</div>
      {preview.items.map((i) => (
        <div className="line" key={i.dish_id}><span>{i.quantity} × {i.name}</span><b>{rupees(i.line_total)}</b></div>
      ))}
      {preview.delivery_fee > 0 && <div className="line"><span className="muted">Delivery</span><b>{rupees(preview.delivery_fee)}</b></div>}
      <div className="line total"><span>Total</span><b>{rupees(preview.total)}</b></div>
      <div className="muted small">Delivering to {preview.delivery_address}</div>
      {preview.requires_acknowledgement && (
        <div className="pill chili" style={{ margin: '10px 0 0' }}>
          {preview.acknowledgement_reasons.includes('over_budget') ? `Above your ${rupees(preview.budget)} budget` : ''}
          {preview.acknowledgement_reasons.length > 1 ? ' and ' : ''}
          {preview.acknowledgement_reasons.includes('high_value') ? 'Above ₹2,000: I will ask you twice' : ''}
        </div>
      )}
      <div className="row between small muted" style={{ margin: '12px 0 4px' }}>
        <span>{expired ? 'Expired' : 'Confirmation expires in'}</span>
        <span className="mono">{Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}</span>
      </div>
      <div className="meter"><div style={{ width: `${pct}%` }} /></div>
      {active && (
        <div className="row" style={{ marginTop: 14 }}>
          <button className="btn primary" disabled={!usable || busy} onClick={onYes}>Yes, place order</button>
          <button className="btn" disabled={busy} onClick={onEdit}>Edit cart</button>
        </div>
      )}
    </div>
  )
}
