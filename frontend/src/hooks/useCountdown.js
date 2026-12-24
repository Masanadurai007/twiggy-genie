import { useEffect, useState } from 'react'

export function useCountdown(isoUtc) {
  const target = isoUtc ? new Date(isoUtc).getTime() : 0
  const [left, setLeft] = useState(() => Math.max(0, Math.round((target - Date.now()) / 1000)))
  useEffect(() => {
    const tick = () => setLeft(Math.max(0, Math.round((target - Date.now()) / 1000)))
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [target])
  return left
}
