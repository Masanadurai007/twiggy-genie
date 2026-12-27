import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { AllergenPicker, DietPicker } from '../components/profile/Pickers'
import { ErrorBox } from '../components/common/Marks'
import { CITIES } from '../utils/constants'

export default function ProfilePage() {
  const { user, saveProfile } = useAuth()
  const [params] = useSearchParams()
  const [f, setF] = useState({ name: user.name, address: user.address, city: user.city, diet: user.diet, allergens: user.allergens, budget: user.budget })
  const [err, setErr] = useState(null)
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr(null); setSaved(false)
    try { await saveProfile({ ...f, budget: Number(f.budget) }); setSaved(true) } catch (er) { setErr(er) } finally { setBusy(false) }
  }
  return (
    <form className="card profile rise" onSubmit={submit}>
      <h2>Profile</h2>
      <p className="muted" style={{ margin: '6px 0 18px' }}>{params.get('welcome') ? 'Welcome! ' : ''}Genie checks these rules on every dish before anything reaches your cart.</p>
      <ErrorBox error={err} />
      {saved && <div className="ok-box" role="status">Saved. Your next order uses these rules.</div>}
      <label className="field"><span>Name</span><input className="input" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
      <label className="field"><span>Delivery address</span><input className="input" value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} /></label>
      <div className="row wrap">
        <label className="field grow"><span>City</span><select className="input" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })}>{CITIES.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label className="field grow"><span>Default budget (₹)</span><input className="input" type="number" min="1" max="100000" value={f.budget} onChange={(e) => setF({ ...f, budget: e.target.value })} /></label>
      </div>
      <div className="field"><span>Diet</span><DietPicker value={f.diet} onChange={(diet) => setF({ ...f, diet })} /></div>
      <div className="field"><span>Allergens</span><AllergenPicker value={f.allergens} onChange={(allergens) => setF({ ...f, allergens })} /></div>
      <button className="btn primary" disabled={busy}>{busy ? 'Saving…' : 'Save profile'}</button>
      <div style={{ marginTop: 22, paddingTop: 14, borderTop: '1px solid var(--line)' }}>
        <Link to="/console" className="muted small" style={{ textDecoration: 'none' }}>Developer access (MCP)</Link>
      </div>
    </form>
  )
}
