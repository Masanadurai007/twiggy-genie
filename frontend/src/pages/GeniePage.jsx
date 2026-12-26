import { useCallback, useEffect, useRef, useState } from 'react'
import CartPanel from '../components/cart/CartPanel'
import GuardrailChecklist from '../components/cart/GuardrailChecklist'
import Composer from '../components/chat/Composer'
import MessageList from '../components/chat/MessageList'
import { auth } from '../api/endpoints'
import { useChatStream } from '../hooks/useChatStream'
import { useVoice } from '../hooks/useVoice'
import { rupees } from '../utils/format'
import { dishImage } from '../utils/foodImages'

export default function GeniePage() {
  const [hinglish, setHinglish] = useState(false)
  const [speak, setSpeak] = useState(false)
  const [draft, setDraft] = useState('')
  const [hints, setHints] = useState({ usual: null, suggestions: null })
  const inputRef = useRef(null)
  const speakRef = useRef(speak)
  speakRef.current = speak

  const voice = useVoice({ lang: hinglish ? 'hi-IN' : 'en-IN', onResult: (t) => setDraft(t) })
  const onReply = useCallback((t) => { if (speakRef.current) voice.speak(t) }, [voice])
  const { messages, send, busy, reset } = useChatStream({ hinglish, onReply })

  useEffect(() => {
    Promise.allSettled([auth.usual(), auth.suggestions()]).then(([u, s]) => setHints({ usual: u.value?.usual, suggestions: s.value }))
  }, [])

  const examples = ['Order something spicy under ₹300 that arrives in 30 minutes', 'A light lunch, I am short on time', 'Dinner for two under ₹600']
  const empty = (
    <div className="empty rise">
      <div className="orb big float-soft" aria-hidden="true" />
      <h2>{hints.suggestions?.greeting || "What's on your mind? I'll find the perfect meal."}</h2>
      <p className="muted">I already know your diet and allergens, so you only say what you feel like.</p>
      <div className="chips center">
        {examples.map((e) => <button key={e} className="pill big" onClick={() => send(e)}>{e}</button>)}
      </div>
      {hints.usual && hints.usual.items.length > 0 && (
        <div className="card usual">
          <span className="pill saffron">Your usual</span>
          <b>{hints.usual.restaurant_name}: {hints.usual.items.map((i) => `${i.quantity} × ${i.name}`).join(', ')}</b>
          <span className="muted small">Ordered {hints.usual.times_ordered} time{hints.usual.times_ordered > 1 ? 's' : ''}
            {hints.usual.skipped_for_your_profile.length ? `. Skipping ${hints.usual.skipped_for_your_profile.join(', ')} for your profile.` : '.'}</span>
          <button className="btn small primary" onClick={() => send('my usual')}>Order my usual</button>
        </div>
      )}
      {hints.suggestions?.picks?.length > 0 && (
        <div className="pick-grid">
          {hints.suggestions.picks.map((p) => (
            <button key={p.restaurant_id} className="pick-card" onClick={() => send(`${p.dish.name} from ${p.restaurant_name}`)}>
              <img src={dishImage(p.dish.name)} alt="" loading="lazy" />
              <div>
                <div style={{ fontWeight: 700, fontSize: 13.5 }}>{p.dish.name}</div>
                <div className="muted small">{p.restaurant_name} · {rupees(p.dish.price)}</div>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  )

  return (
    <div className="genie-layout">
      <section className="chat" aria-label="Chat with Genie">
        <div className="chat-bg-orb one" aria-hidden="true" />
        <div className="chat-bg-orb two" aria-hidden="true" />
        <div className="chat-header">
          <div className="row" style={{ gap: 10 }}>
            <img className="genie-avatar" src="/favicon.svg" alt="Twiggy Genie" />
            <div>
              <div style={{ fontWeight: 800, fontSize: 15, lineHeight: 1.15 }}>Twiggy Genie</div>
              <div className="muted small" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <i className="dot live" style={{ background: 'var(--mint)' }} /> AI Food Assistant
              </div>
            </div>
          </div>
          <span className="pill mint">Guardrails Active</span>
        </div>
        {voice.listening && (
          <div className="voice-stage" role="status" aria-live="polite">
            <div className="voice-bot-wrap">
              <img className="voice-bot-img" src="/images/genie-voice-bot.jpg" alt="Genie Voice Assistant" />
            </div>
            <div className="voice-waves" aria-hidden="true">
              <span /><span /><span /><span /><span />
            </div>
            <div>
              <h3 style={{ color: '#ffffff' }}>Genie is Listening…</h3>
              <p className="small" style={{ color: '#fed7aa', marginTop: 4 }}>Tell me what you're craving, or tap below to stop.</p>
            </div>
            <button type="button" className="voice-mic-btn" onClick={voice.stop} aria-label="Stop voice listening">
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                <rect x="9" y="3" width="6" height="12" rx="3" />
                <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
              </svg>
            </button>
          </div>
        )}
        <MessageList messages={messages} busy={busy} onSend={send} onEdit={() => inputRef.current?.focus()} empty={empty} />
        <Composer onSend={send} busy={busy} hinglish={hinglish} setHinglish={setHinglish} speakReplies={speak} setSpeakReplies={setSpeak}
          voice={voice} draft={draft} onDraftUsed={() => setDraft('')} inputRef={inputRef} />
        {messages.length > 0 && <button className="link center-link" onClick={reset} disabled={busy}>Start a new conversation</button>}
      </section>
      <aside className="side"><CartPanel /><GuardrailChecklist /></aside>
    </div>
  )
}
