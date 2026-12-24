import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { streamSSE } from '../api/client'
import { chat as chatApi, orders } from '../api/endpoints'
import { useCart } from '../context/CartContext'
import { useOrderEvents } from './useOrderEvents'
import { STATUS_LABEL } from '../utils/constants'

let seq = 0
const uid = () => `m${Date.now()}_${seq++}`

function reducer(state, a) {
  const last = state[state.length - 1]
  const patchLast = (fn) => state.map((m, i) => (i === state.length - 1 ? fn(m) : m))
  switch (a.type) {
    case 'reset': return a.messages
    case 'user': return [...state, { id: uid(), role: 'user', text: a.text }]
    case 'genie_start': return [...state, { id: uid(), role: 'genie', text: '', trace: [], streaming: true }]
    case 'token': return last?.role === 'genie' ? patchLast((m) => ({ ...m, text: m.text + a.text })) : state
    case 'tool_call': return patchLast((m) => ({ ...m, trace: [...m.trace, { id: a.ev.id, name: a.ev.name, args: a.ev.args, status: 'running' }] }))
    case 'tool_result': return patchLast((m) => ({ ...m, trace: m.trace.map((t) => t.id === a.ev.id
      ? { ...t, status: a.ev.blocked ? 'blocked' : a.ev.ok ? 'ok' : 'error', ms: a.ev.ms, summary: a.ev.summary, error: a.ev.error } : t) }))
    case 'preview': return patchLast((m) => ({ ...m, preview: a.preview }))
    case 'order': return patchLast((m) => ({ ...m, order: a.order }))
    case 'error': return patchLast((m) => ({ ...m, notice: a.message }))
    case 'done': return patchLast((m) => ({ ...m, streaming: false }))
    case 'system': return [...state, { id: uid(), role: 'system', text: a.text, status: a.status }]
    default: return state
  }
}

export function useChatStream({ hinglish, onReply }) {
  const [messages, dispatch] = useReducer(reducer, [])
  const [busy, setBusy] = useState(false)
  const [trackedOrder, setTrackedOrder] = useState(null)
  const seen = useRef(new Set())
  const { setCart, refresh } = useCart()
  const abort = useRef(null)

  // Restore the conversation and resume tracking an active order after a reload.
  useEffect(() => {
    let alive = true
    chatApi.history().then((h) => {
      if (alive && h.messages.length) dispatch({ type: 'reset', messages: h.messages.map((m) => ({ id: uid(), role: m.role === 'assistant' ? 'genie' : 'user', text: m.content, trace: [] })) })
    }).catch(() => {})
    orders.active().then((r) => { if (alive && r.order) setTrackedOrder(r.order.order_id) }).catch(() => {})
    return () => { alive = false; abort.current?.abort() }
  }, [])

  // G3: live order status pushed into the chat.
  useOrderEvents(trackedOrder, (ev) => {
    const key = `${trackedOrder}:${ev.id}`
    if (seen.current.has(key)) return
    seen.current.add(key)
    dispatch({ type: 'system', status: ev.status, text: `${trackedOrder} · ${STATUS_LABEL[ev.status] || ev.status}: ${ev.message}` })
  })

  const send = useCallback(async (text) => {
    const message = text.trim()
    if (!message || busy) return
    setBusy(true)
    dispatch({ type: 'user', text: message })
    dispatch({ type: 'genie_start' })
    abort.current = new AbortController()
    let reply = ''
    try {
      await streamSSE('/api/chat', { method: 'POST', body: { message, hinglish }, signal: abort.current.signal }, (event, d) => {
        if (event === 'token') { reply += d.text; dispatch({ type: 'token', text: d.text }) }
        else if (event === 'tool_call') dispatch({ type: 'tool_call', ev: d })
        else if (event === 'tool_result') dispatch({ type: 'tool_result', ev: d })
        else if (event === 'cart') setCart(d.cart)
        else if (event === 'preview') dispatch({ type: 'preview', preview: d.preview })
        else if (event === 'order') { dispatch({ type: 'order', order: d.order }); if (d.order.status === 'PLACED') setTrackedOrder(d.order.order_id) }
        else if (event === 'error') dispatch({ type: 'error', message: d.message })
      })
    } catch (e) {
      dispatch({ type: 'error', message: e.message })
    } finally {
      dispatch({ type: 'done' })
      setBusy(false)
      refresh()
      if (reply) onReply?.(reply)
    }
  }, [busy, hinglish, setCart, refresh, onReply])

  const reset = useCallback(async () => {
    await chatApi.reset()
    dispatch({ type: 'reset', messages: [] })
    await refresh()
  }, [refresh])

  return { messages, send, busy, reset }
}
