import ToolList from '../components/console/ToolList'
import TokenGenerator from '../components/console/TokenGenerator'

export default function ConsolePage() {
  const mcpUrl = `${location.origin}/mcp`
  return (
    <div className="stack" style={{ gap: 22 }}>
      <div><h1>Connect any assistant</h1><p className="muted">Streamable HTTP · bearer token per user · works in Claude Desktop, Cursor and MCP Inspector</p></div>
      <div className="two">
        <div className="card stack"><b>MCP endpoint</b><div className="code mono" style={{ color: 'var(--mint)' }}>{mcpUrl}</div>
          <b>Confirmation flow, enforced in code</b>
          <div className="flow">
            <div><span className="mono" style={{ color: 'var(--saffron)' }}>preview_order</span><small>Locks the cart, user and expiry. Returns a one-time id.</small></div>
            <i>→</i>
            <div><span className="mono" style={{ color: 'var(--violet-soft)' }}>user says yes</span><small>Over budget or above ₹2,000 asks a second time.</small></div>
            <i>→</i>
            <div><span className="mono" style={{ color: 'var(--mint)' }}>place_order</span><small>Valid, unexpired, single-use, matching cart, or it is rejected.</small></div>
          </div>
        </div>
        <TokenGenerator mcpUrl={mcpUrl} />
      </div>
      <h2>Tools</h2>
      <ToolList />
    </div>
  )
}
