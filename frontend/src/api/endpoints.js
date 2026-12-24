import { api } from './client'

export const auth = {
  signup: (b) => api('/api/auth/signup', { method: 'POST', body: b }),
  login: (b) => api('/api/auth/login', { method: 'POST', body: b }),
  logout: () => api('/api/auth/logout', { method: 'POST' }),
  me: () => api('/api/me'),
  update: (b) => api('/api/me', { method: 'PUT', body: b }),
  usual: () => api('/api/me/usual'),
  suggestions: () => api('/api/me/suggestions'),
  evalToken: (b) => api('/api/eval/token', { method: 'POST', body: b }),
}
export const restaurants = {
  list: (city) => api('/api/restaurants', { params: { city } }),
  search: (params) => api('/api/restaurants/search', { params }),
  menu: (id) => api(`/api/restaurants/${id}/menu`),
}
export const cart = {
  get: () => api('/api/cart'),
  add: (b) => api('/api/cart/items', { method: 'POST', body: b }),
  clear: () => api('/api/cart', { method: 'DELETE' }),
}
export const orders = {
  list: () => api('/api/orders'),
  active: () => api('/api/orders/active'),
  get: (id) => api(`/api/orders/${id}`),
  cancel: (id) => api(`/api/orders/${id}/cancel`, { method: 'POST' }),
}
export const chat = {
  history: () => api('/api/chat/history'),
  reset: () => api('/api/chat', { method: 'DELETE' }),
}
export const evals = { latest: () => api('/api/evals/latest') }
