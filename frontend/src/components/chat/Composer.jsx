import { useEffect, useRef, useState } from 'react'
import { useVoice } from '../../hooks/useVoice'

export default function Composer({ onSend, busy, hinglish, setHinglish, speakReplies, setSpeakReplies, voice, draft, onDraftUsed, inputRef }) {
  const [text, setText] = useState('')
  const local = useRef(null)
  const ref = inputRef || local

  useEffect(() => { if (draft) { setText(draft); onDraftUsed?.(); ref.current?.focus() } }, [draft, onDraftUsed, ref])

  const submit = (e) => {
    e.preventDefault()
    if (!text.trim() || busy) return
    onSend(text)
    setText('')
  }
  return (
    <form className="composer" onSubmit={submit}>
      <label className="sr-only" htmlFor="msg">Message Genie</label>
      <input id="msg" ref={ref} className="composer-input" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000}
        placeholder={hinglish ? 'Kuch spicy chahiye under 300…' : 'Order something spicy under ₹300, no peanuts…'} autoComplete="off" />
      <button type="button" className={'pill' + (hinglish ? ' violet' : '')} aria-pressed={hinglish} onClick={() => setHinglish(!hinglish)}>Hinglish {hinglish ? 'on' : 'off'}</button>
      {voice.canSpeak && (
        <button type="button" className={'pill' + (speakReplies ? ' violet' : '')} aria-pressed={speakReplies} onClick={() => setSpeakReplies(!speakReplies)}>Read aloud</button>
      )}
      {voice.supported && (
        <button type="button" className={'btn small' + (voice.listening ? ' primary' : '')} aria-label={voice.listening ? 'Stop listening' : 'Speak your order'}
          onClick={voice.listening ? voice.stop : voice.start}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
        </button>
      )}
      <button className="btn primary" disabled={busy || !text.trim()}>{busy ? 'Thinking…' : 'Send'}</button>
    </form>
  )
}
