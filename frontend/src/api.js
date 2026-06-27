// Thin API client. /api is proxied to the Django backend by Vite (see vite.config.js).
const BASE = '/api'

async function get(path) {
  const res = await fetch(BASE + path)
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`)
  return res.json()
}

async function post(path, body) {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) throw new Error(`POST ${path} -> ${res.status}`)
  return res.json()
}

export const fetchOverview = () => get('/overview/')
export const fetchGoldMine = (page = 1) => get(`/gold-mine/?page=${page}`)
export const fetchNextPair = () => get('/admin/cluster-audit/next/')
export const submitDecision = (body) => post('/admin/cluster-audit/decide/', body)
