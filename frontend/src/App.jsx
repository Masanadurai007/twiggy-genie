import { Navigate, Route, Routes } from 'react-router-dom'
import Navbar from './components/common/Navbar'
import { Spinner } from './components/common/Marks'
import { useAuth } from './context/AuthContext'
import AuthPage from './pages/AuthPage'
import ConsolePage from './pages/ConsolePage'
import DiscoverPage from './pages/DiscoverPage'
import EvalsPage from './pages/EvalsPage'
import GeniePage from './pages/GeniePage'
import MenuPage from './pages/MenuPage'
import ProfilePage from './pages/ProfilePage'
import TrackPage from './pages/TrackPage'

export default function App() {
  const { user, loading } = useAuth()
  return (
    <div className="app">
      <Navbar />
      <main className="main">
        {loading ? <div className="row center"><Spinner /></div> : !user ? (
          <Routes><Route path="*" element={<AuthPage />} /></Routes>
        ) : (
          <Routes>
            <Route path="/" element={<GeniePage />} />
            <Route path="/discover" element={<DiscoverPage />} />
            <Route path="/restaurant/:id" element={<MenuPage />} />
            <Route path="/track" element={<TrackPage />} />
            <Route path="/console" element={<ConsolePage />} />
            <Route path="/evals" element={<EvalsPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        )}
      </main>
    </div>
  )
}
