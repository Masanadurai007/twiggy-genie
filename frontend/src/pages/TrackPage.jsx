import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import LiveFeed from '../components/tracking/LiveFeed'
import OrderStepper from '../components/tracking/OrderStepper'
import { ErrorBox, Skeletons } from '../components/common/Marks'
import { orders } from '../api/endpoints'
import { useOrderEvents } from '../hooks/useOrderEvents'
import { STATUS_LABEL } from '../utils/constants'
import { eta, rupees } from '../utils/format'

export default function TrackPage() {
  const [params, setParams] = useSearchParams()
  const [list, setList] = useState(null)
  const [order, setOrder] = useState(null)
  const [err, setErr] = useState(null)
  const selected = params.get('order')

  const load = useCallback(async () => {
    try {
      const { orders: all } = await orders.list()
      setList(all)
      const pick = selected ? all.find((o) => o.order_id === selected) : all[0]
      setOrder(pick || null)
    } catch (e) { setErr(e) }
  }, [selected])
  useEffect(() => { load() }, [load])

  const live = order && !['DELIVERED', 'CANCELLED'].includes(order.status)
  useOrderEvents(live ? order.order_id : null, (ev) => {
    setOrder((o) => o && (o.timeline.some((t) => t.status === ev.status) ? o
      : { ...o, status: ev.status, can_cancel: ['PLACED', 'ACCEPTED'].includes(ev.status), timeline: [...o.timeline, ev] }))
  })

  const cancel = async () => {
    setErr(null)
    try { setOrder(await orders.cancel(order.order_id)) } catch (e) { setErr(e); load() }
  }

  if (!list && !err) return <Skeletons n={2} />
  if (list && list.length === 0) return <div className="card empty"><h2>No orders yet</h2><p className="muted">Ask Genie for something to eat.</p><Link className="btn primary" to="/">Open Genie</Link></div>
  return (
    <div className="stack">
      <ErrorBox error={err} />
      {order && (
        <>
          <div className="row between wrap">
            <div><span className="pill violet mono">{order.order_id}{live ? ' · live' : ''}</span>
              <h1 style={{ marginTop: 8 }}>{order.status === 'DELIVERED' ? 'Delivered. Enjoy!' : order.status === 'CANCELLED' ? 'Order cancelled' : `${STATUS_LABEL[order.status]}`}</h1>
              <p className="muted">{order.restaurant_name} · {rupees(order.total)}{live ? ` · about ${eta(order.eta_minutes)}` : ''} · {order.address}</p></div>
            {order.can_cancel
              ? <button className="btn danger" onClick={cancel}>Cancel order</button>
              : live && <span className="btn" style={{ opacity: 0.6 }}>Cancellation closed</span>}
          </div>
          <div className="card"><OrderStepper status={order.status} timeline={order.timeline} />
            {live && <div className="progress" />}</div>
          <div className="two">
            <div className="card"><h3>Items</h3>{order.items.map((i) => <div className="line" key={i.dish_id}><span>{i.quantity} × {i.name}</span><b>{rupees(i.unit_price * i.quantity)}</b></div>)}
              <div className="line total"><span>Total</span><b>{rupees(order.total)}</b></div></div>
            <LiveFeed events={order.timeline} live={live} />
          </div>
        </>
      )}
      {list.length > 1 && (
        <div className="card"><h3 style={{ marginBottom: 6 }}>All orders</h3>
          {list.map((o) => (
            <button key={o.order_id} className={'order-pick' + (order?.order_id === o.order_id ? ' on' : '')} onClick={() => setParams({ order: o.order_id })}>
              <span className="mono">{o.order_id}</span><span className="grow">{o.restaurant_name}</span><span className="pill">{STATUS_LABEL[o.status]}</span><b>{rupees(o.total)}</b>
            </button>
          ))}</div>
      )}
    </div>
  )
}
