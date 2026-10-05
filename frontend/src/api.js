// Thin API client. /api is proxied to the Django backend by Vite (see vite.config.js).
const BASE = '/api'

// `signal` (AbortController) lets a view cancel a request it no longer needs (H-150).
async function get(path, { signal } = {}) {
  const res = await fetch(BASE + path, { signal })
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`)
  return res.json()
}

// Django's CSRF cookie (set by any Django page, e.g. /admin). With a session cookie DRF
// enforces CSRF, and a POST without this header was rejected with 403 (H-134).
function csrfToken() {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return m ? decodeURIComponent(m[1]) : null
}

async function post(path, body) {
  const token = csrfToken()
  const res = await fetch(BASE + path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(token ? { 'X-CSRFToken': token } : {}) },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    let detail = ''
    try { detail = JSON.stringify(await res.json()) } catch { /* not JSON */ }
    throw new Error(`POST ${path} -> ${res.status} ${detail}`)
  }
  return res.json()
}

// Query string from an object, skipping empty values.
const qs = (params = {}) => {
  const u = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '' && v !== false) u.set(k, v === true ? '1' : String(v))
  })
  const s = u.toString()
  return s ? `?${s}` : ''
}

export const fetchOverview = () => get('/overview/')
export const fetchGoldMine = (page = 1) => get(`/gold-mine/?page=${page}`)
export const fetchNextPair = () => get('/admin/cluster-audit/next/')
export const submitDecision = (body) => post('/admin/cluster-audit/decide/', body)

// ── API v2 (docs/ui-v2.md) ─────────────────────────────────────────────────
export const fetchOverviewV2 = (params) => get(`/v2/overview/${qs(params)}`)
export const fetchBuildsV2 = (opts) => get('/v2/builds/', opts)
export const fetchWinnersV2 = (params, opts) => get(`/v2/winners/${qs(params)}`, opts)
export const fetchClusterV2 = (id, opts) => get(`/v2/clusters/${id}/`, opts)
export const fetchFamiliesV2 = (params, opts) => get(`/v2/families/${qs(params)}`, opts)
export const fetchCatalogV2 = (params, opts) => get(`/v2/catalog/${qs(params)}`, opts)
export const fetchReviewPairs = (params, opts) => get(`/v2/review/pairs/${qs(params)}`, opts)
export const postPairLabel = (body) => post('/v2/review/pairs/', body)
export const fetchReviewStats = (opts) => get('/v2/review/stats/', opts)

// Sonda de pauta en Meta meta-v0 (agente-meta-2, D-670…D-674): una persona anota lo que ve en la Biblioteca de anuncios.
export const postAdProbe = (body) => post('/v2/meta/probes/', body)
export const fetchMetaQueue = (params, opts) => get(`/v2/meta/queue/${qs(params)}`, opts)
export const postMetaQueue = (body) => post('/v2/meta/queue/', body)
export const fetchAdProbes =(params, opts) => get(`/v2/meta/probes/${qs(params)}`, opts)
