// «Catálogo por tipo» (D-515, D-473): los tipos «de catálogo» (relojes, camisetas, perfumes, bolsos… muchos modelos
// intercambiables) fuera de la lista de ganadores, como herramienta para quien quiere una tienda de variedad. Cada tipo
// con sus modelos únicos (pocos proveedores), costo y proveedores; al abrirlo, las tarjetas de sus modelos.
import { useEffect, useState } from 'react'
import { ArrowLeft, LayoutGrid, Search, Users } from 'lucide-react'
import { fetchCatalogV2, fetchWinnersV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import { ExplorerCard, MAX_SUPPLIERS } from './SaturationExplorer.jsx'
import { Img, Pager, fmtN, money, useDebounced } from './shared.jsx'

const ORDERINGS = [['models', 'Más modelos únicos'], ['suppliers', 'Más proveedores del tipo'], ['price', 'Costo más bajo']]

function TypeCard({ t, onOpen }) {
  return (
    <button className="card v2-card sx-card" onClick={() => onOpen(t)}>
      <div className="thumb"><Img src={t.image} alt={t.noun || ''} /></div>
      <div className="body">
        <div className="title" title={t.label || ''}>«{t.noun}»{t.label ? <span className="v2-muted"> · como «{t.label}»</span> : null}</div>
        <div className="sx-catalog" title="Modelos únicos: productos distintos del tipo que venden pocos proveedores (en la vista elegida)">
          <LayoutGrid size={13} />
          <span><b>{fmtN(t.models_in_list)}</b> modelos únicos · {fmtN(t.deliverable)} con margen real</span>
        </div>
        <div className="v2-muted"><Users size={12} style={{ verticalAlign: '-2px' }} /> {fmtN(t.identities)} proveedores del tipo ·
          {' '}{fmtN(t.models_in_build)} modelos en todo el catálogo</div>
        <div className="v2-muted">Costo: {money(t.price_min)} – {money(t.price_max)}</div>
      </div>
    </button>
  )
}

export default function CatalogV2() {
  const [q, setQ] = useState('')
  const dq = useDebounced(q)
  const [maxSup, setMaxSup] = useState('2')
  const [onlyValue, setOnlyValue] = useState(true)
  const [ordering, setOrdering] = useState('models')
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [type, setType] = useState(null) // the open type group
  const [models, setModels] = useState(null)
  const [mPage, setMPage] = useState(1)
  const [open, setOpen] = useState(null)

  useEffect(() => { setPage(1) }, [dq, maxSup, onlyValue, ordering])
  useEffect(() => {
    const ctrl = new AbortController()
    fetchCatalogV2({ q: dq, max_suppliers: maxSup, deliverable: onlyValue ? 1 : undefined, ordering, page },
      { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) { setData(d); setErr(null) } })
      .catch((e) => { if (!ctrl.signal.aborted && e?.name !== 'AbortError') setErr(String(e)) })
    return () => ctrl.abort()
  }, [dq, maxSup, onlyValue, ordering, page])
  useEffect(() => { setMPage(1) }, [type, maxSup, onlyValue])
  useEffect(() => {
    if (!type) { setModels(null); return undefined }
    const ctrl = new AbortController()
    fetchWinnersV2({ max_suppliers: maxSup, type_group: type.type_group, deliverable: onlyValue ? 1 : undefined, page: mPage },
      { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) setModels(d) })
      .catch(() => {})
    return () => ctrl.abort()
  }, [type, maxSup, onlyValue, mPage])

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">v2 · tipos de catálogo · tiendas de variedad</div>
        <h1>Catálogo por tipo</h1>
        <p>Relojes de moda, camisetas, perfumes, bolsos, gorras…: tipos con <b>muchos modelos intercambiables</b> (como
          camisetas verdes, rojas y azules). No compiten como un producto único, así que no están en la lista de ganadores:
          aquí se agrupan por tipo, con sus <b>modelos únicos</b> (los que venden pocos proveedores), para quien quiere una
          tienda de variedad.</p>
      </div>
      <div className="toolbar v2-toolbar sx-toolbar">
        {!type && (
          <label className="v2-search"><Search size={15} />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar tipo (reloj, camiseta…)" />
          </label>
        )}
        <select value={maxSup} onChange={(e) => setMaxSup(e.target.value)} aria-label="Máximo de proveedores por modelo">
          {MAX_SUPPLIERS.map((m) => <option key={m} value={String(m)}>{m === 1 ? 'Modelos de 1 proveedor' : `Modelos de hasta ${m} proveedores`}</option>)}
        </select>
        {!type && (
          <select value={ordering} onChange={(e) => setOrdering(e.target.value)} aria-label="Orden">
            {ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
          </select>
        )}
        <label className="v2-check" title="Solo modelos que pasan la compuerta de valor (sin baratijas)">
          <input type="checkbox" checked={onlyValue} onChange={(e) => setOnlyValue(e.target.checked)} />solo con margen real</label>
        <span className="nav-spacer" />
        {!type && data && <span className="count-pill"><LayoutGrid size={13} style={{ verticalAlign: '-2px' }} /> <b>{fmtN(data.count)}</b> tipos · build <b>{data.build_version || '—'}</b></span>}
      </div>

      {type ? (
        <>
          <div className="sx-group-banner">
            <button type="button" className="v2-link" onClick={() => setType(null)}><ArrowLeft size={14} /> todos los tipos</button>
            <span>Modelos únicos del tipo <b>«{type.noun}»</b>{type.label ? <> (como «{type.label}»)</> : null}:
              {' '}{models ? fmtN(models.count) : '…'} · {fmtN(type.identities)} proveedores del tipo</span>
          </div>
          {!models ? <div className="loading"><div className="spinner" />Cargando modelos…</div> : (
            <div className="grid">
              {models.results.map((w) => <ExplorerCard key={w.winner_id} w={w} m={Number(maxSup)} onOpen={setOpen} />)}
            </div>
          )}
          <Pager data={models} page={mPage} setPage={setMPage} />
        </>
      ) : err ? (
        <div className="empty-state">No se pudo consultar la API v2. {err}</div>
      ) : !data ? (
        <div className="loading"><div className="spinner" />Cargando tipos…</div>
      ) : data.results.length === 0 ? (
        <div className="empty-state">
          <div className="big">Sin tipos de catálogo</div>
          {data.type_version ? 'Ningún tipo coincide con los filtros.' : 'Este build no se midió con la competencia del tipo (score_type_competition).'}
        </div>
      ) : (
        <>
          <div className="grid">{data.results.map((t) => <TypeCard key={t.type_group} t={t} onOpen={setType} />)}</div>
          <Pager data={data} page={page} setPage={setPage} />
        </>
      )}
      {open && <ClusterDrawer clusterId={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
