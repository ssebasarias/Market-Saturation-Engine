// "Ganadores v2": winner candidates with distinct-supplier saturation, uncertainty and verification status.
import { useEffect, useState } from 'react'
import { Search, Users, Trophy } from 'lucide-react'
import { fetchOverviewV2, fetchWinnersV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import {
  DemoBanner, Img, PBar, Pager, STATUSES, STATUS_LABEL, StatusBadge, TIERS, TIER_LABEL, TierBadge,
  dominioLabel, marginPct, num, priceRange, useDebounced,
} from './shared.jsx'

const ORDERINGS = [
  ['score', 'Puntaje'],
  ['p_low', 'P(S≤2)'],
  ['rank', 'Rank'],
  ['suppliers', 'Menos proveedores'],
  ['margin', 'Margen'],
]

function WinnerCard({ w, onOpen }) {
  const verified = w.n_suppliers_verified
  return (
    <button className="card v2-card" onClick={() => onOpen(w.cluster_id)}>
      <div className="thumb">
        <Img src={w.image} alt={w.canonical_title} />
        <div className={`ws ${w.winner_score >= 0.7 ? 'hot' : ''}`}>★ {num(w.winner_score)}</div>
        {w.rank != null && <div className="v2-rank">#{w.rank}</div>}
      </div>
      <div className="body">
        <div className="title" title={w.canonical_title}>{w.canonical_title || 'Sin título'}</div>
        <div className="chips">
          <TierBadge tier={w.competition_tier} />
          <span className="chip" title={w.supplier_names.join(' · ')}>
            <Users size={12} />{w.n_suppliers} {w.n_suppliers === 1 ? 'proveedor' : 'proveedores'}
            {verified != null && verified !== w.n_suppliers && <b className="v2-warn"> → {verified}</b>}
          </span>
          <StatusBadge status={w.verification_status} />
        </div>
        <PBar p={w.p_low_saturation} upper={w.s_upper90} />
        <div className="meta">
          <span className="price v2-price">{priceRange(w.price_min, w.price_max)}</span>
          <span className="chip margin">{marginPct(w.margin_est)} margen</span>
        </div>
        <div className="v2-card-foot">
          <span>{dominioLabel(w.dominio_uso) || 'sin dominio'}</span>
          {(w.concept_name || w.concept_key) && <span title={w.concept_key}>· {w.concept_name || w.concept_key}</span>}
          <span className="v2-muted">· {w.n_listings} listados</span>
        </div>
      </div>
    </button>
  )
}

export default function WinnersV2() {
  const [ov, setOv] = useState(null)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [tier, setTier] = useState('')
  const [dominio, setDominio] = useState('')
  const [ordering, setOrdering] = useState('score')
  const [candidate, setCandidate] = useState(false)
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(null)
  const dq = useDebounced(q)

  useEffect(() => { fetchOverviewV2().then(setOv).catch(() => setOv(null)) }, [])
  useEffect(() => { setPage(1) }, [dq, status, tier, dominio, ordering, candidate])
  useEffect(() => {
    setLoading(true)
    fetchWinnersV2({ q: dq, status, tier, dominio, ordering, candidate, page })
      .then((d) => { setData(d); setErr(null) })
      .catch((e) => setErr(String(e)))
      .finally(() => setLoading(false))
  }, [dq, status, tier, dominio, ordering, candidate, page])

  const byStatus = ov?.winners?.by_status || {}

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">v2 · proveedores distintos · incertidumbre explícita</div>
        <h1>Ganadores v2</h1>
        <p>Cada tarjeta es un <b>clúster de producto</b> (el mismo artículo físico entre proveedores). La saturación se mide en
          <b> proveedores distintos</b> con listados vendibles, no en listados. <b>P(S≤2)</b> es la probabilidad de que en realidad
          haya dos proveedores o menos; el estado dice si los duplicados dudosos ya pasaron por verificación.</p>
      </div>

      <DemoBanner build={ov?.build_version} isDemo={ov?.is_demo} />

      <div className="toolbar v2-toolbar">
        <label className="v2-search"><Search size={15} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar producto o concepto…" />
        </label>
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Estado de verificación">
          <option value="">Todos los estados</option>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]} ({byStatus[s] ?? 0})</option>)}
        </select>
        <select value={tier} onChange={(e) => setTier(e.target.value)} aria-label="Competencia">
          <option value="">Toda competencia</option>
          {TIERS.map((t) => <option key={t} value={t}>{TIER_LABEL[t]}</option>)}
        </select>
        <select value={dominio} onChange={(e) => setDominio(e.target.value)} aria-label="Dominio">
          <option value="">Todos los dominios</option>
          {(ov?.dominios || []).map((d) => (
            <option key={d.dominio_uso} value={d.dominio_uso}>{dominioLabel(d.dominio_uso)} ({d.n_winners})</option>
          ))}
        </select>
        <select value={ordering} onChange={(e) => setOrdering(e.target.value)} aria-label="Orden">
          {ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
        </select>
        <label className="v2-check"><input type="checkbox" checked={candidate} onChange={(e) => setCandidate(e.target.checked)} />solo candidatos</label>
        <span className="nav-spacer" />
        {data && <span className="count-pill"><Trophy size={13} style={{ verticalAlign: '-2px' }} /> <b>{data.count}</b> ganadores · build <b>{data.build_version || '—'}</b></span>}
      </div>

      {err ? (
        <div className="empty-state">No se pudo consultar la API v2. {err}</div>
      ) : !data ? (
        <div className="loading"><div className="spinner" />Cargando ganadores…</div>
      ) : data.results.length === 0 ? (
        <div className="empty-state">
          <div className="big">Sin ganadores</div>
          {data.build_version ? 'Ningún ganador coincide con los filtros.' : 'Todavía no hay ningún build v2. Ejecuta el clusterizador v2 o `py manage.py seed_v2_demo`.'}
        </div>
      ) : (
        <div className={`grid ${loading ? 'v2-dim' : ''}`}>
          {data.results.map((w) => <WinnerCard key={w.winner_id} w={w} onOpen={setOpen} />)}
        </div>
      )}
      <Pager data={data} page={page} setPage={setPage} />
      {open && <ClusterDrawer clusterId={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
