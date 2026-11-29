// All calls to the FastAPI backend (proxied to :8000 by Vite in dev)
const K = 'p2r_token'
export const tok = () => localStorage.getItem(K)
export const setTok = t => (t ? localStorage.setItem(K, t) : localStorage.removeItem(K))

async function call(path, opt = {}) {
  const headers = { ...(opt.headers || {}) }
  if (tok()) headers.Authorization = 'Bearer ' + tok()
  const r = await fetch('/api' + path, { ...opt, headers })
  if (!r.ok) {
    let m = 'Request failed'
    try { m = (await r.json()).detail || m } catch { /* ignore */ }
    throw new Error(typeof m === 'string' ? m : 'Invalid request')
  }
  return r.json()
}
const J = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export const api = {
  register: b => call('/auth/register', J('POST', b)),
  login: b => call('/auth/login', J('POST', b)),
  me: () => call('/auth/me'),
  samples: () => call('/samples'),
  sample: n => call('/sample/' + n, { method: 'POST' }),
  analyze: (file, width) => { const fd = new FormData(); fd.append('file', file); if (width) fd.append('width_m', width); return call('/analyze', { method: 'POST', body: fd }) },
  projects: () => call('/projects'),
  project: id => call('/projects/' + id),
  save: (id, plan) => call('/projects/' + id, J('PUT', { plan })),
  remove: id => call('/projects/' + id, { method: 'DELETE' }),
  ask: (question, plan) => call('/ask', J('POST', { question, plan })),
  imageUrl: id => `/api/projects/${id}/image?t=${tok()}`,
}
