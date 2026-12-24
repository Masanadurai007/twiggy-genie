import { useEffect, useState } from 'react'
import { StatCards, RunTable } from '../components/evals/EvalViews'
import { ErrorBox, Skeletons } from '../components/common/Marks'
import { evals } from '../api/endpoints'

export default function EvalsPage() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState(null)
  useEffect(() => { evals.latest().then(setD).catch(setErr) }, [])
  if (err) return <ErrorBox error={err} />
  if (!d) return <Skeletons n={3} />
  if (!d.available) return <div className="card"><h2>No eval run yet</h2><p className="muted" style={{ marginTop: 6 }}>Run <span className="mono">python evals/run_evals.py --base-url {location.origin}</span> and reload.</p></div>
  return (
    <div className="stack" style={{ gap: 20 }}>
      <div><h1>Evals</h1>
        <p className="muted">{d.summary.intents_run} sample intents run end to end through Genie and the MCP tools · {d.label} · {new Date(d.ran_at).toLocaleString()}</p></div>
      {/mock/i.test(d.label) && <div className="error-box">This run used the rule-based stand-in, not a real language model. It checks the plumbing and the server-side rules, not model quality.</div>}
      <StatCards s={d.summary} />
      <RunTable rows={d.intents} />
    </div>
  )
}
