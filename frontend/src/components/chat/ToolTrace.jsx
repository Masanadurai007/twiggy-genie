const DOT = { running: 'var(--saffron)', ok: 'var(--mint)', blocked: 'var(--chili)', error: 'var(--chili)' }

function argText(args) {
  const parts = Object.entries(args || {}).filter(([, v]) => v !== '' && v != null && v !== false).map(([k, v]) => `${k}=${v}`)
  return parts.join(' · ')
}

export default function ToolTrace({ trace }) {
  if (!trace?.length) return null
  const blocked = trace.filter((t) => t.status === 'blocked' || t.status === 'error').length
  return (
    <details className="card trace" open>
      <summary>
        <b>Tool calls</b>
        <span className="pill mono">{trace.length} call{trace.length > 1 ? 's' : ''}{blocked ? ` · ${blocked} refused` : ''}</span>
      </summary>
      {trace.map((t, i) => (
        <div key={t.id || i} className="trace-row mono rise" style={{ '--d': `${i * 0.05}s` }}>
          <i className={'dot' + (t.status === 'running' ? ' live' : '')} style={{ background: DOT[t.status] }} />
          <b style={{ color: t.status === 'ok' || t.status === 'running' ? undefined : 'var(--chili)' }}>{t.name}</b>
          <span className="muted trace-args">{argText(t.args)}</span>
          <span className="trace-end" style={{ color: t.status === 'ok' ? 'var(--muted)' : 'var(--chili)' }}>
            {t.status === 'running' ? '…' : t.status === 'ok' ? `${t.summary || 'ok'} · ${t.ms} ms`
              : t.status === 'blocked' ? 'blocked by policy' : (t.error?.error_code || 'error').replace(/_/g, ' ')}
          </span>
          {(t.status === 'error' || t.status === 'blocked') && t.error?.message && (
            <span className="trace-reason">{t.error.message}</span>
          )}
        </div>
      ))}
    </details>
  )
}
