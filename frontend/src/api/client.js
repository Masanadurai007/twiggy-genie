const BASE = import.meta.env.VITE_API_URL || ''
const KEY = 'twiggy_token'
let token = localStorage.getItem(KEY) || ''
const listeners = new Set()

export const getToken = () => token
export function setToken(t) {
  token = t || ''
  if (t) localStorage.setItem(KEY, t)
  else localStorage.removeItem(KEY)
}
export const onUnauthorized = (fn) => (listeners.add(fn), () => listeners.delete(fn))

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message)
    this.status = status
    this.code = code
    this.details = details || {}
  }
}

function headers(extra) {
  return { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...extra }
}

async function toError(res) {
  let e = {}
  try { e = (await res.json()).error || {} } catch { /* non-JSON error body */ }
  if (res.status === 401 && token) listeners.forEach((fn) => fn())
  return new ApiError(res.status, e.code || 'http_error', e.message || `Request failed (${res.status})`, e.details)
}

export async function api(path, { method = 'GET', body, params } = {}) {
  const qs = params ? '?' + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== '' && v != null && v !== false)) : ''
  let res
  try {
    res = await fetch(BASE + path + qs, { method, headers: headers(), body: body ? JSON.stringify(body) : undefined })
  } catch {
    throw new ApiError(0, 'network', 'Cannot reach the server. Check your connection.')
  }
  if (!res.ok) throw await toError(res)
  return res.status === 204 ? null : res.json()
}

/** Read a Server-Sent-Events response with fetch so the Authorization header can be sent. */
export async function streamSSE(path, { method = 'GET', body, signal } = {}, onEvent) {
  let res
  try {
    res = await fetch(BASE + path, { method, headers: headers({ Accept: 'text/event-stream' }), body: body ? JSON.stringify(body) : undefined, signal })
  } catch (e) {
    if (e.name === 'AbortError') return
    throw new ApiError(0, 'network', 'Cannot reach the server. Check your connection.')
  }
  if (!res.ok) throw await toError(res)
  const reader = res.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  try {
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      buf += dec.decode(value, { stream: true })
      let i
      while ((i = buf.indexOf('\n\n')) >= 0) {
        const chunk = buf.slice(0, i)
        buf = buf.slice(i + 2)
        let event = 'message'
        let data = ''
        for (const line of chunk.split('\n')) {
          if (line.startsWith('event:')) event = line.slice(6).trim()
          else if (line.startsWith('data:')) data += line.slice(5).trim()
        }
        if (data) {
          try { onEvent(event, JSON.parse(data)) } catch { /* ignore malformed event */ }
        }
      }
    }
  } catch (e) {
    if (e.name !== 'AbortError') throw e
  }
}
