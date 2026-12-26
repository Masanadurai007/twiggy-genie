import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import OrderPreviewCard from './OrderPreviewCard'
import ToolTrace from './ToolTrace'
import { STATUS_LABEL } from '../../utils/constants'
import { rupees } from '../../utils/format'

export default function MessageList({ messages, busy, onSend, onEdit, empty }) {
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages])
  const lastPreviewId = [...messages].reverse().find((m) => m.preview)?.id

  if (!messages.length) return <div className="thread">{empty}</div>
  return (
    <div className="thread" role="log" aria-live="polite" aria-label="Conversation with Genie">
      {messages.map((m, idx) => {
        if (m.role === 'user') return <div key={m.id} className="bubble user rise">{m.text}</div>
        if (m.role === 'system') {
          return <div key={m.id} className="live-note rise"><i className="dot live" />{m.text}</div>
        }
        return (
          <div key={m.id} className="genie-row rise">
            <img className="genie-avatar" src="/favicon.svg" alt="" aria-hidden="true" />
            <div className="stack grow">
              <ToolTrace trace={m.trace} />
              {(m.text || m.streaming) && (
                <div className="genie-text">{m.text}{m.streaming && <span className="caret">▍</span>}</div>
              )}
              {m.notice && <div className="error-box">{m.notice}</div>}
              {m.preview && (
                <OrderPreviewCard preview={m.preview} active={m.id === lastPreviewId && !busy && !messages.slice(idx + 1).some((x) => x.order?.status === 'PLACED')}
                  busy={busy} onYes={() => onSend('yes')} onEdit={onEdit} />
              )}
              {m.order && (
                <div className={'card order-note rise' + (m.order.status === 'CANCELLED' ? ' bad' : '')}>
                  <b>{m.order.order_id} · {STATUS_LABEL[m.order.status] || m.order.status}</b>
                  <span className="muted">{m.order.restaurant_name} · {rupees(m.order.total)}</span>
                  <Link className="btn small primary" to={`/track?order=${m.order.order_id}`}>Track live</Link>
                </div>
              )}
            </div>
          </div>
        )
      })}
      <div ref={end} />
    </div>
  )
}
