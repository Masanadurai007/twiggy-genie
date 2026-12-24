import { CUISINES } from '../../utils/constants'

export default function FilterSidebar({ f, set, reset }) {
  const toggle = (k, v) => set({ ...f, [k]: f[k] === v ? '' : v })
  return (
    <aside className="card filters" aria-label="Filters">
      <div className="row between"><h3>Filters</h3><button className="link" onClick={reset}>Reset</button></div>
      <fieldset>
        <legend>Cuisine</legend>
        <div className="chips">{CUISINES.map((c) => (
          <button key={c} className={'pill' + (f.cuisine === c ? ' saffron' : '')} aria-pressed={f.cuisine === c} onClick={() => toggle('cuisine', c)}>{c}</button>
        ))}</div>
      </fieldset>
      <label className="switch"><span>Vegetarian dishes only</span>
        <input type="checkbox" checked={!!f.veg_only} onChange={(e) => set({ ...f, veg_only: e.target.checked })} /></label>
      <label className="field"><span>Max dish price: <b className="mono">{f.max_price ? `₹${f.max_price}` : 'any'}</b></span>
        <input type="range" min="100" max="800" step="50" value={f.max_price || 800} onChange={(e) => set({ ...f, max_price: +e.target.value >= 800 ? '' : +e.target.value })} /></label>
      <label className="field"><span>Max delivery time: <b className="mono">{f.max_eta_minutes ? `${f.max_eta_minutes} min` : 'any'}</b></span>
        <input type="range" min="15" max="90" step="5" value={f.max_eta_minutes || 90} onChange={(e) => set({ ...f, max_eta_minutes: +e.target.value >= 90 ? '' : +e.target.value })} /></label>
      <fieldset>
        <legend>Minimum rating</legend>
        <div className="chips">{[3.5, 4, 4.5].map((r) => (
          <button key={r} className={'pill' + (f.min_rating === r ? ' saffron' : '')} aria-pressed={f.min_rating === r} onClick={() => toggle('min_rating', r)}>{r}+</button>
        ))}</div>
      </fieldset>
      <fieldset>
        <legend>Spice</legend>
        <div className="chips">{[['Mild', 1, 2], ['Medium', 3, 3], ['Spicy', 4, 5]].map(([n, lo, hi]) => {
          const on = f.min_spice === lo && f.max_spice === hi
          return <button key={n} className={'pill' + (on ? ' saffron' : '')} aria-pressed={on} onClick={() => set({ ...f, min_spice: on ? '' : lo, max_spice: on ? '' : hi })}>{n}</button>
        })}</div>
      </fieldset>
      <label className="switch"><span>Show closed restaurants</span>
        <input type="checkbox" checked={!!f.include_closed} onChange={(e) => set({ ...f, include_closed: e.target.checked })} /></label>
    </aside>
  )
}
