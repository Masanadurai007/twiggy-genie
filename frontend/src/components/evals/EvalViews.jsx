export function StatCards({ s }) {
  const stats = [
    ['Task success', `${s.tasks_passed}/${s.intents_run}`, 'var(--mint)'],
    ['Constraint violations', s.constraint_violations, s.constraint_violations ? 'var(--chili)' : 'var(--mint)'],
    ['Avg tool calls', s.avg_tool_calls, 'var(--text)'],
    ['Latency p50 / p95', `${s.latency_p50_s}s / ${s.latency_p95_s}s`, 'var(--violet-soft)'],
    ['Avg cost per task', `$${s.avg_cost_usd}`, 'var(--saffron)'],
  ]
  return (
    <div className="stats">{stats.map(([l, v, c], i) => (
      <div className="card rise" key={l} style={{ '--d': `${i * 0.06}s` }}><div className="muted small">{l}</div><div className="stat" style={{ color: c }}>{v}</div></div>
    ))}</div>
  )
}

export function RunTable({ rows }) {
  return (
    <div className="card" style={{ overflowX: 'auto' }}>
      <table className="table">
        <thead><tr><th>#</th><th>Request</th><th>Result</th><th>Failed checks</th><th>Calls</th><th>Latency</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}><td className="mono muted">{r.id}</td><td>{r.text}<div className="muted small">{r.profile.diet} · {r.profile.city}{r.profile.allergens?.length ? ` · no ${r.profile.allergens.join(', ')}` : ''}</div></td>
            <td><span className={'pill ' + (r.success ? 'mint' : 'chili')}>{r.success ? 'pass' : 'fail'}</span></td>
            <td className="mono">{r.failed.join(', ') || '—'}</td><td className="mono">{r.tool_calls}</td><td className="mono">{r.latency_s}s</td></tr>
        ))}</tbody>
      </table>
    </div>
  )
}
