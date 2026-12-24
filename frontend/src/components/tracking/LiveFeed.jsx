import { STATUS_LABEL } from '../../utils/constants'
import { clock } from '../../utils/format'

export default function LiveFeed({ events, live }) {
  return (
    <section className="card" aria-label="Live feed">
      <div className="row between"><h3>Live feed</h3>{live && <span className="pill mint"><i className="dot live" style={{ background: 'var(--mint)' }} />live</span>}</div>
      <div className="mono feed">
        {events.map((e) => <div key={e.status + e.at} className="rise"><span style={{ color: 'var(--mint)' }}>{clock(e.at)}</span> {STATUS_LABEL[e.status] || e.status} · {e.message}</div>)}
        {live && <div className="muted">waiting for the next update…</div>}
      </div>
    </section>
  )
}
