import { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function Dashboard({ user, onLogout, onOpen }) {
  const [list, setList] = useState([]); const [samples, setSamples] = useState({}); const [busy, setBusy] = useState('')
  const [err, setErr] = useState(''); const [width, setWidth] = useState(''); const [drag, setDrag] = useState(false)
  const refresh = () => api.projects().then(setList).catch(e => setErr(e.message))
  useEffect(() => { refresh(); api.samples().then(setSamples).catch(() => {}) }, [])
  const run = async (fn, msg) => { setBusy(msg); setErr(''); try { onOpen(await fn()) } catch (e) { setErr(e.message); setBusy('') } }
  const upload = f => f && run(() => api.analyze(f, width), 'Analyzing blueprint → building 3D model…')
  const open = id => run(() => api.project(id), 'Opening project…')
  const del = async id => { if (confirm('Delete this project?')) { await api.remove(id); refresh() } }
  return (
    <div className="app">
      <nav><div className="logo sm">Plan2Reality <span>AI</span></div>
        <div className="who">👤 {user.name} <button className="btn ghost sm" onClick={onLogout}>Log out</button></div></nav>
      <div className="dash">
        <section className="card new">
          <h3>New analysis</h3>
          <label className={'drop' + (drag ? ' on' : '')} onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
            onDrop={e => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files[0]) }}>
            <div className="ico">📐</div><b>Drop a floor plan here</b><span>or click to browse (PNG / JPG)</span>
            <input type="file" accept="image/*" hidden onChange={e => upload(e.target.files[0])} />
          </label>
          <input className="in" type="number" min="1" placeholder="Real building width in metres (optional, calibrates scale)" value={width} onChange={e => setWidth(e.target.value)} />
          <div className="lbl">Or try a sample blueprint</div>
          <div className="chips">{Object.entries(samples).map(([id, n]) => <button key={id} onClick={() => run(() => api.sample(id), 'Analyzing sample…')}>{n}</button>)}</div>
          {busy && <div className="busy">⏳ {busy}</div>}{err && <div className="err">{err}</div>}
        </section>
        <section className="projects">
          <h3>My projects <small>({list.length})</small></h3>
          {!list.length ? <div className="empty">No projects yet — upload a blueprint or try a sample.</div> :
            <div className="pgrid">{list.map(p => (
              <div className="pcard" key={p.id}>
                <img src={api.imageUrl(p.id)} alt="" onClick={() => open(p.id)} />
                <div className="pb"><b>{p.name}</b>
                  <small>{p.rooms} rooms · {p.doors} doors · {p.windows} windows · {p.area} m²</small>
                  <small>{p.created}</small>
                  <div className="row"><button className="btn sm" onClick={() => open(p.id)}>Open 3D</button><button className="btn ghost sm" onClick={() => del(p.id)}>Delete</button></div>
                </div></div>))}</div>}
        </section>
      </div>
    </div>
  )
}
