import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { auth } from '../api/endpoints'
import { getToken, onUnauthorized, setToken } from '../api/client'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!getToken())

  const signOut = useCallback(() => { setToken(''); setUser(null) }, [])

  useEffect(() => {
    if (!getToken()) return
    auth.me().then(setUser).catch(signOut).finally(() => setLoading(false))
  }, [signOut])

  useEffect(() => onUnauthorized(signOut), [signOut])

  const value = useMemo(() => ({
    user, loading,
    async login(email, password) { const r = await auth.login({ email, password }); setToken(r.token); setUser(r.user) },
    async signup(body) { const r = await auth.signup(body); setToken(r.token); setUser(r.user) },
    async logout() { try { await auth.logout() } catch { /* token may already be gone */ } signOut() },
    async saveProfile(body) { const u = await auth.update(body); setUser(u); return u },
    adoptToken(t) { setToken(t); return auth.me().then(setUser) },
  }), [user, loading, signOut])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
