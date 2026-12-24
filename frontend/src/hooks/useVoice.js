import { useCallback, useEffect, useRef, useState } from 'react'

/** Bonus: speech in (Web Speech API) and speech out (speechSynthesis). Degrades silently where unsupported. */
export function useVoice({ lang = 'en-IN', onResult }) {
  const Rec = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
  const [listening, setListening] = useState(false)
  const rec = useRef(null)
  const cb = useRef(onResult)
  cb.current = onResult

  const start = useCallback(() => {
    if (!Rec || listening) return
    const r = new Rec()
    r.lang = lang
    r.interimResults = false
    r.maxAlternatives = 1
    r.onresult = (e) => cb.current?.(e.results[0][0].transcript)
    r.onend = () => setListening(false)
    r.onerror = () => setListening(false)
    rec.current = r
    setListening(true)
    r.start()
  }, [Rec, lang, listening])

  const stop = useCallback(() => rec.current?.stop(), [])
  useEffect(() => () => rec.current?.abort?.(), [])

  const speak = useCallback((text) => {
    if (!('speechSynthesis' in window) || !text) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = lang
    window.speechSynthesis.speak(u)
  }, [lang])

  return { supported: !!Rec, listening, start, stop, speak, canSpeak: typeof window !== 'undefined' && 'speechSynthesis' in window }
}
