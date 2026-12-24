import { useEffect, useRef } from 'react'
import { streamSSE } from '../api/client'

/** Subscribe to live status events of one order (G3). Calls onEvent for every status change. */
export function useOrderEvents(orderId, onEvent) {
  const cb = useRef(onEvent)
  cb.current = onEvent
  useEffect(() => {
    if (!orderId) return undefined
    const ctrl = new AbortController()
    let stopped = false
    ;(async () => {
      for (let attempt = 0; attempt < 5 && !stopped; attempt += 1) {
        try {
          let ended = false
          await streamSSE(`/api/orders/${orderId}/events`, { signal: ctrl.signal }, (event, data) => {
            if (event === 'status') cb.current(data)
            if (event === 'end') ended = true
          })
          if (ended || ctrl.signal.aborted) return
        } catch { /* reconnect below */ }
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)))
      }
    })()
    return () => { stopped = true; ctrl.abort() }
  }, [orderId])
}
