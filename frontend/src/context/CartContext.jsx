import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { cart as cartApi } from '../api/endpoints'
import { useAuth } from './AuthContext'

const Ctx = createContext(null)
export const useCart = () => useContext(Ctx)

export function CartProvider({ children }) {
  const { user } = useAuth()
  const [cart, setCart] = useState(null)

  const refresh = useCallback(async () => {
    try { setCart(await cartApi.get()) } catch { /* shown elsewhere */ }
  }, [])

  useEffect(() => { if (user) refresh(); else setCart(null) }, [user, refresh])

  const value = useMemo(() => ({
    cart, setCart, refresh,
    async add(body) { const c = await cartApi.add(body); setCart(c); return c },
    async clear() { setCart(await cartApi.clear()) },
  }), [cart, refresh])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
