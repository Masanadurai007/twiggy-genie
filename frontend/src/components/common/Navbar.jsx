import { NavLink, Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useCart } from '../../context/CartContext'

const LINKS = [['/', 'Genie'], ['/discover', 'Discover'], ['/track', 'Orders'], ['/console', 'MCP'], ['/evals', 'Evals'], ['/profile', 'Profile']]

export default function Navbar() {
  const { user, logout } = useAuth()
  const { cart } = useCart()
  return (
    <header className="nav">
      <Link to="/" className="logo">
        <img className="logo-mark" src="/favicon.svg" alt="" />
        <span>twiggy<b>·genie</b></span>
      </Link>
      {user && (
        <nav aria-label="Main">
          {LINKS.map(([to, text]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => 'nav-link' + (isActive ? ' on' : '')}>
              {text}{text === 'Genie' && cart?.item_count ? <b className="badge">{cart.item_count}</b> : null}
            </NavLink>
          ))}
          <button className="nav-link" onClick={logout}>Log out</button>
        </nav>
      )}
    </header>
  )
}
