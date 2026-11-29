import { useEffect, useState } from 'react'
import { api, tok, setTok } from './api.js'
import Login from './pages/Login.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Workspace from './pages/Workspace.jsx'

export default function App() {
  const [user, setUser] = useState(null); const [ready, setReady] = useState(false); const [proj, setProj] = useState(null)
  useEffect(() => {
    if (!tok()) { setReady(true); return }
    api.me().then(setUser).catch(() => setTok(null)).finally(() => setReady(true))
  }, [])
  const logout = () => { setTok(null); setUser(null); setProj(null) }
  if (!ready) return <div className="center">Loading…</div>
  if (!user) return <Login onAuth={(t, u) => { setTok(t); setUser(u) }} />
  if (proj) return <Workspace project={proj} onBack={() => setProj(null)} />
  return <Dashboard user={user} onLogout={logout} onOpen={setProj} />
}
