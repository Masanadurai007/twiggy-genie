const COLORS = { veg: 'var(--mint)', egg: 'var(--saffron)', nonveg: 'var(--chili)' }
const NAMES = { veg: 'Vegetarian', egg: 'Contains egg', nonveg: 'Non-vegetarian' }

export function VegMark({ type }) {
  const c = COLORS[type] || COLORS.veg
  return (
    <span className="vegmark" style={{ borderColor: c }} role="img" aria-label={NAMES[type]} title={NAMES[type]}>
      <i style={{ background: c }} />
    </span>
  )
}

export function Spice({ level = 1 }) {
  return (
    <span className="spice" role="img" aria-label={`Spice ${level} of 5`} title={`Spice ${level} of 5`}>
      {[1, 2, 3, 4, 5].map((n) => <i key={n} className={n <= level ? 'on' : ''} />)}
    </span>
  )
}

export function Spinner() { return <span className="spinner" role="status" aria-label="Loading" /> }

export function Skeletons({ n = 6 }) {
  return <div className="grid-cards">{Array.from({ length: n }, (_, i) => <div className="skeleton" key={i} />)}</div>
}

export function ErrorBox({ error }) {
  return error ? <div className="error-box" role="alert">{error.message || String(error)}</div> : null
}
