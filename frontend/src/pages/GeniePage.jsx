import { useCallback, useEffect, useRef, useState } from 'react'
import CartPanel from '../components/cart/CartPanel'
import GuardrailChecklist from '../components/cart/GuardrailChecklist'
import Composer from '../components/chat/Composer'
import MessageList from '../components/chat/MessageList'
import { auth } from '../api/endpoints'
import { useChatStream } from '../hooks/useChatStream'
import { useVoice } from '../hooks/useVoice'
import { rupees } from '../utils/format'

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
      <div className="orb big" aria-hidden="true" />
      <h2>{hints.suggestions?.greeting || 'What are you hungry for?'}</h2>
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
        <div className="chips center">{hints.suggestions.picks.map((p) => (
          <button key={p.restaurant_id} className="pill big violet" onClick={() => send(`${p.dish.name} from ${p.restaurant_name}`)}>{p.dish.name} · {rupees(p.dish.price)}</button>
        ))}</div>
      )}
    </div>
  )

  return (
    <div className="genie-layout">
      <section className="chat" aria-label="Chat with Genie">
        <MessageList messages={messages} busy={busy} onSend={send} onEdit={() => inputRef.current?.focus()} empty={empty} />
        <Composer onSend={send} busy={busy} hinglish={hinglish} setHinglish={setHinglish} speakReplies={speak} setSpeakReplies={setSpeak}
          voice={voice} draft={draft} onDraftUsed={() => setDraft('')} inputRef={inputRef} />
        {messages.length > 0 && <button className="link center-link" onClick={reset} disabled={busy}>Start a new conversation</button>}
      </section>
      <aside className="side"><CartPanel /><GuardrailChecklist /></aside>
    </div>
  )
}
