import { STATUS_FLOW, STATUS_LABEL } from '../../utils/constants'
import { clock } from '../../utils/format'

export default function OrderStepper({ status, timeline }) {
  const idx = STATUS_FLOW.indexOf(status)
  const at = Object.fromEntries((timeline || []).map((e) => [e.status, e.at]))
  if (status === 'CANCELLED') return <div className="pill chili">Cancelled</div>
  return (
    <ol className="stepper" aria-label="Order progress">
      {STATUS_FLOW.map((s, i) => {
        const state = i < idx || status === 'DELIVERED' ? 'done' : i === idx ? 'now' : 'todo'
        return (
          <li key={s} className={state} aria-current={state === 'now' ? 'step' : undefined}>
            <div className="bar"><i /><span /></div>
            <b className="mono">{STATUS_LABEL[s]}</b>
            <small className="muted">{at[s] ? clock(at[s]) : ''}</small>
          </li>
        )
      })}
    </ol>
  )
}
