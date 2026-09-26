// "Ganadores v2": winner candidates with distinct-supplier saturation, uncertainty and verification status.
// A *winner* is a candidate (is_candidate). By default only candidates are listed; "ver todos los
// clústeres" shows every scored PRODUCT cluster with its tier (H-151).
import { useEffect, useState } from 'react'
import { Search, Users, Trophy } from 'lucide-react'
import { fetchOverviewV2, fetchWinnersV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import {
  BASES, BASIS_LABEL, CandidateBadge, DemoBanner, Img, PBar, Pager, STATUSES, STATUS_LABEL, StatusBadge, TIERS,
  TIER_LABEL, TierBadge,
  dominioLabel, fmtN, marginPct, num, plural, priceRange, showStatus, useDebounced,
} from './shared.jsx'

const ORDERINGS = [
  ['score', 'Puntaje'],
  ['p_low', 'P(S≤2)'],
  ['rank', 'Rank'],
  ['suppliers', 'Menos proveedores'],
  ['margin', 'Margen'],
  ['rank_v2', 'Ranking v2 (valor)'],
]

function WinnerCard({ w, onOpen }) {
  const verified = w.n_suppliers_verified
  return (
    <button className="card v2-card" onClick={() => onOpen(w.cluster_id)}>
      <div className="thumb">
        <Img src={w.image} alt={w.canonical_title} />
        <div className={`ws ${w.winner_score >= 0.7 ? 'hot' : ''}`}>★ {num(w.winner_score)}</div>
        {w.is_candidate && w.rank != null && <div className="v2-rank">#{fmtN(w.rank)}</div>}
      </div>
      <div className="body">
        <div className="title" title={w.canonical_title}>{w.canonical_title || 'Sin título'}</div>
        <div className="chips">
          {w.is_candidate && <CandidateBadge />}
          <TierBadge tier={w.competition_tier} />
          <span className="chip" title={w.supplier_names.join(' · ')}>
            <Users size={12} />{plural(w.n_suppliers, 'proveedor', 'proveedores')}
            {w.n_accounts != null && w.n_accounts > w.n_suppliers && (
              <span className="v2-muted" title={`cuentas de Dropi; varias cuentas del mismo proveedor cuentan como uno (identidad ${w.supplier_identity_version || ''})`}>
                {' '}({plural(w.n_accounts, 'cuenta', 'cuentas')})
              </span>
            )}
            {verified != null && verified !== w.n_suppliers && <b className="v2-warn" title="proveedores tras la verificación"> → {fmtN(verified)}</b>}
          </span>
          {showStatus(w, w.n_suppliers) && <StatusBadge status={w.verification_status} basis={w.verification_basis} />}
          {w.is_deliverable && (
            <span className="chip" title="Pasa la compuerta de valor de ranking-v2 (precio, margen, stock, título, foto)">
              entregable{w.rank_v2 != null ? ` · v2 #${fmtN(w.rank_v2)}` : ''}
            </span>
          )}
          {w.is_candidate && w.is_deliverable === false && (w.gate_failed || []).length > 0 && (
            <span className="chip v2-muted" title="Reglas de la compuerta de valor (ranking-v2) que lo excluyen">
              excluido: {w.gate_failed.join(', ')}
            </span>
          )}
        </div>
        <PBar p={w.p_low_saturation} upper={w.s_upper90} />
        <div className="meta">
          <span className="price v2-price">{priceRange(w.price_min, w.price_max)}</span>
          <span className="chip margin">{marginPct(w.margin_est)} margen</span>
        </div>
        <div className="v2-card-foot">
          <span>{dominioLabel(w.dominio_uso) || 'sin dominio'}</span>
          {(w.concept_name || w.concept_key) && <span title={w.concept_key}>· {w.concept_name || w.concept_key}</span>}
          <span className="v2-muted">· {plural(w.n_listings, 'listado', 'listados')}</span>
        </div>
      </div>
    </button>
  )
}

export default function WinnersV2() {
  const [ov, setOv] = useState(null)
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [basis, setBasis] = useState('') // D-149 (1): verified by the judge or by the scorer
  const [tier, setTier] = useState('')
  const [dominio, setDominio] = useState('')
  const [ordering, setOrdering] = useState('score')
  const [candidate, setCandidate] = useState(true) // default: winners = candidates only (H-151)
  const [deliverable, setDeliverable] = useState(false) // ranking-v2 value gate (D-230)
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(null)
  const dq = useDebounced(q)

  useEffect(() => { fetchOverviewV2().then(setOv).catch(() => setOv(null)) }, [])
  useEffect(() => { setPage(1) }, [dq, status, basis, tier, dominio, ordering, candidate, deliverable])
  useEffect(() => {
    // Cancel the previous request: a slower answer (or the 404 of page N with new filters, before the
    // page resets to 1) must not overwrite the newer one (H-195).
    const ctrl = new AbortController()
    setLoading(true)
    fetchWinnersV2({ q: dq, status, basis, tier, dominio, ordering, candidate, deliverable, page }, { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) { setData(d); setErr(null) } })
      .catch((e) => { if (!ctrl.signal.aborted && e?.name !== 'AbortError') setErr(String(e)) })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false) })
    return () => ctrl.abort()
  }, [dq, status, basis, tier, dominio, ordering, candidate, deliverable, page])

  const byStatus = (candidate ? ov?.winners?.candidates_by_status : ov?.winners?.by_status) || {}
  const noun = candidate ? ['ganador', 'ganadores'] : ['clúster', 'clústeres']

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">v2 · proveedores distintos · incertidumbre explícita</div>
        <h1>Ganadores v2</h1>
        <p>Cada tarjeta es un <b>clúster de producto</b> (el mismo artículo físico entre proveedores). La saturación se mide en
          <b> proveedores distintos</b> con listados vendibles, no en listados. <b>P(S≤2)</b> es la probabilidad de que en realidad
          haya dos proveedores o menos; el estado dice si los duplicados dudosos ya pasaron por verificación.
          Un <b>ganador</b> es un <b>candidato</b>: un clúster con P(S≤2) alta que pasó la selección (FDR bayesiana). Por defecto
          solo se listan los candidatos; «ver todos los clústeres» muestra el resto con su nivel de competencia.</p>
      </div>

      <DemoBanner build={ov?.build_version} isDemo={ov?.is_demo} />

      <div className="toolbar v2-toolbar">
        <label className="v2-search"><Search size={15} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar producto o concepto…" />
        </label>
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Estado de verificación">
          <option value="">Todos los estados</option>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]} ({fmtN(byStatus[s] ?? 0)})</option>)}
        </select>
        <select value={basis} onChange={(e) => setBasis(e.target.value)} aria-label="Base de la verificación"
          title="Quién resolvió los pares dudosos: el juez, el scorer calibrado, el anotador Claude, varios o ninguno (no había)">
          <option value="">Verificación: cualquier base</option>
          {BASES.map((b) => <option key={b} value={b}>Resueltos por: {BASIS_LABEL[b]}</option>)}
        </select>
        <select value={tier} onChange={(e) => setTier(e.target.value)} aria-label="Competencia">
          <option value="">Toda competencia</option>
          {TIERS.map((t) => <option key={t} value={t}>{TIER_LABEL[t]}</option>)}
        </select>
        <select value={dominio} onChange={(e) => setDominio(e.target.value)} aria-label="Dominio">
          <option value="">Todos los dominios</option>
          {(ov?.dominios || []).map((d) => (
            <option key={d.dominio_uso} value={d.dominio_uso}>{dominioLabel(d.dominio_uso)} ({fmtN(d.n_winners)})</option>
          ))}
        </select>
        <select value={ordering} onChange={(e) => setOrdering(e.target.value)} aria-label="Orden">
          {ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
        </select>
        <label className="v2-check" title="Por defecto solo se listan los ganadores candidatos">
          <input type="checkbox" checked={!candidate} onChange={(e) => setCandidate(!e.target.checked)} />ver todos los clústeres</label>
        <label className="v2-check" title="Solo los candidatos que pasan la compuerta de valor de ranking-v2, en orden rank_v2 (vacío si el build no se ordenó con ranking-v2)">
          <input type="checkbox" checked={deliverable}
            onChange={(e) => { setDeliverable(e.target.checked); if (e.target.checked) setOrdering('rank_v2') }} />entregables</label>
        <span className="nav-spacer" />
        {data && <span className="count-pill"><Trophy size={13} style={{ verticalAlign: '-2px' }} /> <b>{fmtN(data.count)}</b> {data.count === 1 ? noun[0] : noun[1]} · build <b>{data.build_version || '—'}</b></span>}
      </div>

      {err ? (
        <div className="empty-state">No se pudo consultar la API v2. {err}</div>
      ) : !data ? (
        <div className="loading"><div className="spinner" />Cargando ganadores…</div>
      ) : data.results.length === 0 ? (
        <div className="empty-state">
          <div className="big">Sin {noun[1]}</div>
          {data.build_version ? `Ningún ${noun[0]} coincide con los filtros.` : 'Todavía no hay ningún build v2. Ejecuta el clusterizador v2 o `py manage.py seed_v2_demo`.'}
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
