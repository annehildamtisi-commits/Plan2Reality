import { useRef, useState } from 'react'
import Viewer from '../components/Viewer.jsx'
import { api } from '../api.js'

const TYPES = ['Living Room', 'Bedroom', 'Kitchen', 'Bathroom', 'Toilet', 'Hall', 'Dining', 'Office', 'Open Office', 'Meeting', 'Reception', 'Store']
const CHIPS = ['How many rooms?', 'Largest room?', 'Where is the kitchen?', 'How many windows?', 'Show the emergency exit', 'Total area?']

export default function Workspace({ project, onBack }) {
  const [plan, setPlan] = useState(project.plan); const [walk, setWalk] = useState(false)
  const [hl, setHl] = useState([]); const [hd, setHd] = useState([]); const [sel, setSel] = useState(null)
  const [chat, setChat] = useState([{ t: 'Hi! Ask me about this building — rooms, areas, exits, windows.' }]); const [q, setQ] = useState('')
  const exportRef = useRef(); const room = sel != null ? plan.rooms[sel] : null
  const total = plan.rooms.reduce((a, r) => a + r.area, 0).toFixed(1)

  const ask = async text => {
    if (!text.trim()) return
    setChat(c => [...c, { me: true, t: text }]); setQ('')
    try { const r = await api.ask(text, plan); setHl(r.highlight || []); setHd(r.doors || []); setChat(c => [...c, { t: r.answer }]) }
    catch (e) { setChat(c => [...c, { t: '⚠ ' + e.message }]) }
  }
  const rename = name => {
    const next = { ...plan, rooms: plan.rooms.map(r => (r.id === sel ? { ...r, name, source: 'manual' } : r)) }
    setPlan(next); api.save(project.id, next).catch(() => {})
  }
  const download = async () => {
    const buf = await exportRef.current?.(); if (!buf) return
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([buf], { type: 'model/gltf-binary' }))
    a.download = project.name.replace(/\W+/g, '_') + '.glb'; a.click()
  }
  const pick = id => { setSel(id); setHl([id]); setHd([]) }

  return (
    <div className="app">
      <nav><div className="row"><button className="btn ghost sm" onClick={onBack}>← Dashboard</button><h2>{project.name}</h2></div>
        <div className="row"><button className="btn sm" onClick={() => setWalk(w => !w)}>{walk ? '🛰 Orbit view' : '🚶 Walk through'}</button>
          <button className="btn ghost sm" onClick={download}>⬇ Download 3D (.glb)</button></div></nav>
      <div className="ws">
        <Viewer plan={plan} highlight={hl} hlDoors={hd} walk={walk} onPick={pick} exportRef={exportRef} />
        <aside>
          <div className="card"><h3>✓ Analysis</h3>
            <ul className="stats"><li><b>{plan.rooms.length}</b> rooms</li><li><b>{plan.doors.length}</b> doors</li>
              <li><b>{(plan.windows || []).length}</b> windows</li><li><b>{total}</b> m²</li></ul>
            {room ? <div className="room"><select value={room.name} onChange={e => rename(e.target.value)}>
                {[...new Set([...TYPES, room.name])].map(t => <option key={t}>{t}</option>)}</select>
              <div>{room.area} m² · {room.w.toFixed(1)}×{room.h.toFixed(1)} m</div>
              <div>Connects to: {room.connects.map(c => plan.rooms[c].name).join(', ') || '—'}</div>
              <small>Label source: {room.source}</small></div> : <small>Click a room (3D or list) for details / rename.</small>}
            <div className="chips">{plan.rooms.map(r => <button key={r.id} className={hl.includes(r.id) ? 'on' : ''} onClick={() => pick(r.id)}>{r.name}</button>)}</div>
          </div>
          <div className="card chat"><h3>🧠 Spatial Assistant</h3>
            <div className="msgs">{chat.map((m, i) => <div key={i} className={m.me ? 'me' : 'ai'}>{m.t}</div>)}</div>
            <div className="chips">{CHIPS.map(s => <button key={s} onClick={() => ask(s)}>{s}</button>)}</div>
            <div className="inp"><input value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && ask(q)} placeholder="Ask about this space…" /><button onClick={() => ask(q)}>Ask</button></div>
          </div>
          <div className="card"><h3>📄 Original blueprint</h3><img className="bp" src={api.imageUrl(project.id)} alt="blueprint" /></div>
        </aside>
      </div>
    </div>
  )
}
