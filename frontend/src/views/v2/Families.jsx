// "Familias": family (concept) → product clusters → listings, expandable.
import { useEffect, useState } from 'react'
import { ChevronDown, ChevronRight, Search, Eye } from 'lucide-react'
import { fetchClusterV2, fetchFamiliesV2, fetchOverviewV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import {
  CandidateBadge, DemoBanner, Img, JOIN_LABEL, Pager, StatusBadge, TierBadge, dominioLabel, fmtN, money, num, plural,
  priceRange, showStatus, useDebounced,
} from './shared.jsx'

const ORDERINGS = [['products', 'Más productos'], ['suppliers', 'Más proveedores'], ['winners', 'Más candidatos'], ['title', 'Nombre']]

function Listings({ clusterId, cache, setCache }) {
  const d = cache[clusterId]
  useEffect(() => {
    if (!d) fetchClusterV2(clusterId).then((x) => setCache((c) => ({ ...c, [clusterId]: x }))).catch(() => setCache((c) => ({ ...c, [clusterId]: { error: true } })))
  }, [clusterId, d, setCache])
  if (!d) return <div className="v2-listings v2-muted">Cargando listados…</div>
  if (d.error) return <div className="v2-listings v2-muted">No se pudieron cargar los listados.</div>
  return (
    <div className="v2-listings">
      {d.members.map((m) => (
        <div key={m.id} className="v2-row">
          <Img src={m.image} className="v2-thumb sm" />
          <span className="v2-row-title" title={m.title}>{m.title}<small>#{m.id}</small></span>
          <span className="v2-row-sup">{m.supplier}</span>
          <b className="v2-row-price">{money(m.price)}</b>
          <span className={`v2-join j-${m.join_method}`}>{JOIN_LABEL[m.join_method] || m.join_method}{m.join_confidence != null && ` · ${num(m.join_confidence)}`}</span>
        </div>
      ))}
      {d.members.length < d.n_members && <div className="v2-muted">… {plural(d.n_members - d.members.length, 'listado más', 'listados más')} en el detalle.</div>}
    </div>
  )
}

function ProductRow({ c, open, toggle, onDetail, cache, setCache }) {
  return (
    <div className="v2-prow">
      <div className="v2-prow-head" onClick={toggle}>
        {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        <Img src={c.image} className="v2-thumb" />
        <span className="v2-row-title" title={c.canonical_title}>{c.canonical_title}<small>#{c.cluster_id} · {c.supplier_names.join(' · ')}</small></span>
        <TierBadge tier={c.competition_tier} />
        <span className="v2-muted v2-nowrap">{fmtN(c.n_suppliers)} prov. · {fmtN(c.n_listings)} list.</span>
        <span className="v2-nowrap">{priceRange(c.price_min, c.price_max)}</span>
        {c.winner?.is_candidate && <CandidateBadge rank={c.winner.rank} />}
        {showStatus(c.winner, c.n_suppliers) && <StatusBadge status={c.winner.verification_status} basis={c.winner.verification_basis} />}
        <button className="v2-icon-btn" title="Ver detalle y evidencia" onClick={(e) => { e.stopPropagation(); onDetail(c.cluster_id) }}><Eye size={15} /></button>
      </div>
      {open && <Listings clusterId={c.cluster_id} cache={cache} setCache={setCache} />}
    </div>
  )
}

function FamilyRow({ f, onDetail, cache, setCache }) {
  const [open, setOpen] = useState(false)
  const [openKids, setOpenKids] = useState({})
  return (
    <div className={`v2-fam ${open ? 'open' : ''}`}>
      <div className="v2-fam-head" onClick={() => setOpen(!open)}>
        {open ? <ChevronDown size={17} /> : <ChevronRight size={17} />}
        <Img src={f.image} className="v2-thumb lg" />
        <div className="v2-fam-title">
          <b>{f.canonical_title || 'Familia sin nombre'}</b>
          <small>{dominioLabel(f.dominio_uso) || 'sin dominio'}{(f.concept_name || f.concept_key) && ` · ${f.concept_name || f.concept_key}`}</small>
        </div>
        <div className="v2-fam-kpis">
          <span><b>{fmtN(f.n_products)}</b> {f.n_products === 1 ? 'producto' : 'productos'}</span>
          <span><b>{fmtN(f.total_suppliers)}</b> {f.total_suppliers === 1 ? 'proveedor' : 'proveedores'}</span>
          <span><b>{fmtN(f.n_listings)}</b> {f.n_listings === 1 ? 'listado' : 'listados'}</span>
          <span className={f.candidates_inside ? 'v2-good' : 'v2-muted'} title="Clústeres de producto que son ganadores candidatos">
            <b>{fmtN(f.candidates_inside)}</b> {f.candidates_inside === 1 ? 'candidato' : 'candidatos'}</span>
          <span className="v2-nowrap">{priceRange(f.price_min, f.price_max)}</span>
        </div>
        <button className="v2-icon-btn" title="Ver familia" onClick={(e) => { e.stopPropagation(); onDetail(f.cluster_id) }}><Eye size={15} /></button>
      </div>
      {open && (
        <div className="v2-fam-body">
          {f.children.map((c) => (
            <ProductRow key={c.cluster_id} c={c} open={!!openKids[c.cluster_id]} onDetail={onDetail}
              toggle={() => setOpenKids((o) => ({ ...o, [c.cluster_id]: !o[c.cluster_id] }))} cache={cache} setCache={setCache} />
          ))}
          {f.children_truncated && <div className="v2-muted">Se muestran los primeros {fmtN(f.children.length)} clústeres; abre el detalle de la familia para ver todos.</div>}
        </div>
      )}
    </div>
  )
}

export default function Families() {
  const [ov, setOv] = useState(null)
  const [q, setQ] = useState('')
  const [dominio, setDominio] = useState('')
  const [ordering, setOrdering] = useState('products')
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [detail, setDetail] = useState(null)
  const [cache, setCache] = useState({})
  const dq = useDebounced(q)

  useEffect(() => { fetchOverviewV2().then(setOv).catch(() => setOv(null)) }, [])
  useEffect(() => { setPage(1) }, [dq, dominio, ordering])
  useEffect(() => {
    const ctrl = new AbortController() // the newest filters win (H-195)
    fetchFamiliesV2({ q: dq, dominio, ordering, page }, { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) { setData(d); setErr(null) } })
      .catch((e) => { if (!ctrl.signal.aborted && e?.name !== 'AbortError') setErr(String(e)) })
    return () => ctrl.abort()
  }, [dq, dominio, ordering, page])

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">v2 · dos niveles: familia ⊇ producto</div>
        <h1>Familias</h1>
        <p>Una <b>familia</b> agrupa productos con la misma función y tipo de objeto (el concepto). Dentro, cada
          <b> clúster de producto</b> es el mismo artículo físico entre proveedores, con sus variantes. Despliega una familia para ver
          sus productos y un producto para ver sus listados y cómo entró cada uno al clúster.</p>
      </div>
      <DemoBanner build={ov?.build_version} isDemo={ov?.is_demo} />
      <div className="toolbar v2-toolbar">
        <label className="v2-search"><Search size={15} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar familia o producto…" />
        </label>
        <select value={dominio} onChange={(e) => setDominio(e.target.value)} aria-label="Dominio">
          <option value="">Todos los dominios</option>
          {(ov?.dominios || []).map((d) => <option key={d.dominio_uso} value={d.dominio_uso}>{dominioLabel(d.dominio_uso)}</option>)}
        </select>
        <select value={ordering} onChange={(e) => setOrdering(e.target.value)} aria-label="Orden">
          {ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
        </select>
        <span className="nav-spacer" />
        {data && <span className="count-pill"><b>{fmtN(data.count)}</b> {data.count === 1 ? 'familia' : 'familias'} · build <b>{data.build_version || '—'}</b></span>}
      </div>
      {err ? (
        <div className="empty-state">No se pudo consultar la API v2. {err}</div>
      ) : !data ? (
        <div className="loading"><div className="spinner" />Cargando familias…</div>
      ) : data.results.length === 0 ? (
        <div className="empty-state"><div className="big">Sin familias</div>{data.build_version ? 'Ninguna familia coincide con los filtros.' : 'Todavía no hay ningún build v2.'}</div>
      ) : (
        <div className="v2-fams">
          {data.results.map((f) => <FamilyRow key={f.cluster_id} f={f} onDetail={setDetail} cache={cache} setCache={setCache} />)}
        </div>
      )}
      <Pager data={data} page={page} setPage={setPage} />
      {detail && <ClusterDrawer clusterId={detail} onClose={() => setDetail(null)} />}
    </div>
  )
}
