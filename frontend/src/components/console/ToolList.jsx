import { TOOLS } from '../../utils/constants'

export default function ToolList() {
  return (
    <div className="grid-cards">
      {TOOLS.map(([name, desc, args], i) => (
        <div className="card tool rise" key={name} style={{ '--d': `${i * 0.05}s` }}>
          <div className="row between"><b className="mono" style={{ fontSize: 14, color: 'var(--saffron)' }}>{name}</b><span className="pill">typed in/out</span></div>
          <p className="muted small" style={{ margin: '6px 0' }}>{desc}</p>
          <div className="mono" style={{ color: 'var(--violet-soft)' }}>{args}</div>
        </div>
      ))}
    </div>
  )
}
