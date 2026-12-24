import { useState } from 'react'
import { auth } from '../../api/endpoints'
import { useAuth } from '../../context/AuthContext'
import { DIETS, CITIES } from '../../utils/constants'
import { AllergenPicker } from '../profile/Pickers'
import { ErrorBox } from '../common/Marks'

export default function TokenGenerator({ mcpUrl }) {
  const { user } = useAuth()
  const [form, setForm] = useState({ diet: 'veg', allergens: ['peanut'], city: 'Bengaluru', budget: 500 })
  const [token, setToken] = useState('')
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState('')

  const make = async () => {
    setBusy(true); setErr(null)
    try { setToken((await auth.evalToken({ ...form, budget: Number(form.budget) })).token) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const copy = async (what, text) => { await navigator.clipboard?.writeText(text); setCopied(what); setTimeout(() => setCopied(''), 1500) }
  const t = token || '<your-token>'
  const curl = `curl -X POST ${location.origin}/api/eval/token -H "Content-Type: application/json" -d '${JSON.stringify({ ...form, budget: Number(form.budget) })}'`
  const cursor = JSON.stringify({ mcpServers: { twiggy: { url: mcpUrl, headers: { Authorization: `Bearer ${t}` } } } }, null, 2)
  const desktop = JSON.stringify({ mcpServers: { twiggy: { command: 'npx', args: ['-y', 'mcp-remote', mcpUrl, '--header', `Authorization: Bearer ${t}`] } } }, null, 2)

  return (
    <div className="card stack">
      <h3>Get a test token</h3>
      <p className="muted small">Creates a fresh test user with this profile. The token is your MCP bearer token.</p>
      <ErrorBox error={err} />
      <div className="row wrap">
        <label className="field grow"><span>Diet</span>
          <select className="input" value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })}>{DIETS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}</select></label>
        <label className="field grow"><span>City</span>
          <select className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}>{CITIES.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label className="field grow"><span>Budget (₹)</span>
          <input className="input" type="number" min="1" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} /></label>
      </div>
      <AllergenPicker value={form.allergens} onChange={(allergens) => setForm({ ...form, allergens })} />
      <div className="row"><button className="btn primary" onClick={make} disabled={busy}>{busy ? 'Creating…' : 'Generate token'}</button></div>
      {token && (
        <div className="stack">
          <div className="code mono">{token}</div>
          <div className="row wrap">
            <button className="btn small" onClick={() => copy('token', token)}>{copied === 'token' ? 'Copied' : 'Copy token'}</button>
            <button className="btn small" onClick={() => copy('curl', curl)}>{copied === 'curl' ? 'Copied' : 'Copy curl'}</button>
            <button className="btn small" onClick={() => copy('cursor', cursor)}>{copied === 'cursor' ? 'Copied' : 'Copy Cursor config'}</button>
            <button className="btn small" onClick={() => copy('desktop', desktop)}>{copied === 'desktop' ? 'Copied' : 'Copy Claude Desktop config'}</button>
          </div>
          <p className="muted small">MCP Inspector: run <span className="mono">npx @modelcontextprotocol/inspector</span>, choose Streamable HTTP, paste the URL, add header <span className="mono">Authorization: Bearer {'<token>'}</span>. {user ? '' : ''}</p>
        </div>
      )}
    </div>
  )
}
