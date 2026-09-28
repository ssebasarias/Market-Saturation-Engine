// "Ganadores v2": winner candidates with distinct-supplier saturation, uncertainty and verification status.
// A *winner* is a candidate (is_candidate). By default only candidates are listed; "ver todos los
// clústeres" shows every scored PRODUCT cluster with its tier (H-151).
// Saturation explorer (sat-v1, D-420): the chips "1 / hasta 2 / 3 / 4 proveedores" switch to the view "≤ m
// suppliers" with its own filters (safety, margin, price, category) and cards.
// D-470: the initial view is the explorer with "hasta 2" preselected (same underlying set as the tester's
// list, D-397) — a dropshipper lands on a page that already speaks in "proveedores/margen/observado", not on
// the tester's raw candidate list. "Lista del tester" stays one chip-click away and keeps a direct URL
// (?vista=tester) for whoever already links to it (scripts, bookmarks, D-494 (1)).
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Search, Users, Trophy } from 'lucide-react'
import { fetchOverviewV2, fetchWinnersV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import {
  DEFAULT_MIN_MARGIN, EXPLORER_ORDERINGS, ExplorerCard, ExplorerHelp, MarkupWarning, MIN_MARGIN_OPTIONS, MIN_MARGIN_PCT_OPTIONS, MIN_P_OPTIONS,
  SEEN_OPTIONS, SupplierChips, TYPE_LEVEL_OPTIONS, typeCountLabel, TYPE_KIND_OPTIONS, kindCountLabel,
} from './SaturationExplorer.jsx'
import {
  BASES, BASIS_LABEL, CandidateBadge, DemoBanner, GATE_LABEL, Img, PBar, Pager, STATUSES, STATUS_LABEL, StatusBadge, TIERS,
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
        <div className={`ws ${w.winner_score >= 0.7 ? 'hot' : ''}`}>★ {num(w.winner_score, 3)}</div>
        {w.is_candidate && w.rank != null && <div className="v2-rank">#{fmtN(w.rank)}</div>}
      </div>
      <div className="body">
        <div className="title" title={w.canonical_title}>{w.canonical_title || 'Sin título'}</div>
        <div className="chips">
          {w.is_candidate && <CandidateBadge />}
          <TierBadge tier={w.competition_tier} />
          <span className="chip" title={`${w.supplier_names.join(' · ')} — proveedores distintos que vimos vendiéndolo en Dropi, no una cuenta confirmada de que no haya más (D-467)`}>
            <Users size={12} />{plural(w.n_suppliers, 'proveedor visto', 'proveedores vistos')}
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
          {w.markup_warning && <MarkupWarning />}
          {w.is_candidate && w.is_deliverable === false && (w.gate_failed || []).length > 0 && (
            <span className="chip v2-muted" title="Reglas de la compuerta de valor (ranking-v2) que lo excluyen">
              excluido: {w.gate_failed.map((c) => GATE_LABEL[c] || c).join(', ')}
            </span>
          )}
        </div>
        <PBar p={w.p_low_saturation} upper={w.s_upper90} />
        <div className="meta">
          <span className="price v2-price">{priceRange(w.price_min, w.price_max)}</span>
          <span className="chip margin">{marginPct(w.margin_est)} margen</span>
        </div>
        <div className="v2-card-foot">
          <span>{dominioLabel(w.dominio_uso) || 'sin categoría'}</span>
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
  const [searchParams, setSearchParams] = useSearchParams()
  // saturation explorer (D-420): '' = the tester's list; '1'…'4' = the view "≤ m suppliers".
  // D-470: default '2' (the explorer, "hasta 2"); ?vista=tester opens the tester's list directly.
  const [maxSup, setMaxSup] = useState(() => (searchParams.get('vista') === 'tester' ? '' : '2'))
  const setView = (v) => { setMaxSup(v); setSeen(''); setSearchParams(v === '' ? { vista: 'tester' } : {}, { replace: true }) }
  const [xOrdering, setXOrdering] = useState('score_m')
  const [onlyValue, setOnlyValue] = useState(true) // "solo con margen real": the value gate (no trinkets)
  const [minP, setMinP] = useState('')
  const [minMargin, setMinMargin] = useState(DEFAULT_MIN_MARGIN)
  const [minMarginPct, setMinMarginPct] = useState('')
  const [minPrice, setMinPrice] = useState('')
  const [maxPrice, setMaxPrice] = useState('')
  const [seen, setSeen] = useState('')
  const [scopeAll, setScopeAll] = useState(false)
  const [typeLevel, setTypeLevel] = useState('') // competencia del tipo (D-505): '', 'low', 'low,mid', 'mid', 'high'
  // D-473: one card per catalogue type group (default on), héroe / catálogo filter, and the models of one group
  const [groupCatalog, setGroupCatalog] = useState(true)
  const [typeKind, setTypeKind] = useState('')
  const [typeGroup, setTypeGroup] = useState(null) // {id, noun, label}
  const [counts, setCounts] = useState(null)
  const dq = useDebounced(q)
  const dMinPrice = useDebounced(minPrice, 500)
  const dMaxPrice = useDebounced(maxPrice, 500)
  const explorer = maxSup !== ''

  useEffect(() => { fetchOverviewV2().then(setOv).catch(() => setOv(null)) }, [])
  useEffect(() => { setPage(1) }, [dq, status, basis, tier, dominio, ordering, candidate, deliverable, maxSup, xOrdering,
    onlyValue, minP, minMargin, minMarginPct, dMinPrice, dMaxPrice, seen, scopeAll, typeLevel, groupCatalog, typeKind,
    typeGroup])
  useEffect(() => {
    // Cancel the previous request: a slower answer (or the 404 of page N with new filters, before the
    // page resets to 1) must not overwrite the newer one (H-195).
    const ctrl = new AbortController()
    setLoading(true)
    const params = explorer
      ? {
          max_suppliers: maxSup, q: dq, dominio, ordering: xOrdering, deliverable: onlyValue ? 1 : undefined,
          min_p: minP, min_margin: minMargin, min_margin_pct: minMarginPct,
          min_price: dMinPrice === '' ? undefined : Number(dMinPrice), max_price: dMaxPrice === '' ? undefined : Number(dMaxPrice),
          suppliers: seen, scope: scopeAll ? 'all' : undefined, type_level: typeLevel || undefined,
          type_kind: typeKind || undefined, type_group: typeGroup ? typeGroup.id : undefined,
          group_catalog: groupCatalog && !typeGroup ? 1 : undefined, page,
        }
      : { q: dq, status, basis, tier, dominio, ordering, candidate, deliverable, page }
    fetchWinnersV2(params, { signal: ctrl.signal })
      .then((d) => {
        if (ctrl.signal.aborted) return
        setData(d); setErr(null)
      })
      .catch((e) => { if (!ctrl.signal.aborted && e?.name !== 'AbortError') setErr(String(e)) })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false) })
    return () => ctrl.abort()
  }, [dq, status, basis, tier, dominio, ordering, candidate, deliverable, page, explorer, maxSup, xOrdering, onlyValue,
    minP, minMargin, minMarginPct, dMinPrice, dMaxPrice, seen, scopeAll, typeLevel, groupCatalog, typeKind, typeGroup])

  // Chip counts (meta.explorer_counts) with the explorer's value filters, in both modes: one small request
  useEffect(() => {
    const ctrl = new AbortController()
    fetchWinnersV2({
      max_suppliers: maxSup || 1, page_size: 1, min_margin: minMargin, min_margin_pct: minMarginPct,
      min_price: dMinPrice === '' ? undefined : Number(dMinPrice), max_price: dMaxPrice === '' ? undefined : Number(dMaxPrice),
      dominio: explorer ? dominio : undefined, type_level: explorer && typeLevel ? typeLevel : undefined,
    }, { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) setCounts(d.explorer_counts || null) })
      .catch(() => {})
    return () => ctrl.abort()
  }, [maxSup, explorer, minMargin, minMarginPct, dMinPrice, dMaxPrice, dominio, typeLevel])

  const byStatus = (candidate ? ov?.winners?.candidates_by_status : ov?.winners?.by_status) || {}
  const noun = explorer ? ['producto', 'productos'] : candidate ? ['ganador', 'ganadores'] : ['clúster', 'clústeres']
  const hasExplorer = !!(data?.explorer_version || counts)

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

      {(hasExplorer || explorer) && (
        <SupplierChips value={maxSup} counts={counts} onlyValue={explorer ? onlyValue : true} onChange={setView} />
      )}
      {explorer && <ExplorerHelp m={Number(maxSup)} />}
      {explorer && typeGroup && (
        <div className="sx-group-banner">
          Viendo los modelos del tipo de catálogo <b>«{typeGroup.noun}»</b>{typeGroup.label ? <> (como «{typeGroup.label}»)</> : null}
          <button type="button" className="v2-link" onClick={() => setTypeGroup(null)}>✕ volver a la lista</button>
        </div>
      )}

      {explorer ? (
        <div className="toolbar v2-toolbar sx-toolbar">
          <label className="v2-search"><Search size={15} />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar producto…" />
          </label>
          <select value={dominio} onChange={(e) => setDominio(e.target.value)} aria-label="Categoría">
            <option value="">Todas las categorías</option>
            {(ov?.dominios || []).map((d) => (
              <option key={d.dominio_uso} value={d.dominio_uso}>{dominioLabel(d.dominio_uso)}</option>
            ))}
          </select>
          <select value={minP} onChange={(e) => setMinP(e.target.value)} aria-label="Seguridad mínima"
            title={`Probabilidad mínima de que lo vendan como máximo ${maxSup} proveedores`}>
            {MIN_P_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select value={minMargin} onChange={(e) => setMinMargin(e.target.value)} aria-label="Ganancia mínima por venta"
            title="Sugerido − precio del proveedor, por venta (mínimo $20.000, D-393)">
            {MIN_MARGIN_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select value={minMarginPct} onChange={(e) => setMinMarginPct(e.target.value)} aria-label="Margen mínimo en porcentaje">
            {MIN_MARGIN_PCT_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <label className="sx-price" title="Precio del proveedor (lo que te cobra), en pesos">
            Precio proveedor
            <input type="number" min="0" step="1000" inputMode="numeric" value={minPrice} placeholder="desde"
              onChange={(e) => setMinPrice(e.target.value)} aria-label="Precio mínimo" />
            <input type="number" min="0" step="1000" inputMode="numeric" value={maxPrice} placeholder="hasta"
              onChange={(e) => setMaxPrice(e.target.value)} aria-label="Precio máximo" />
          </label>
          <select value={seen} onChange={(e) => setSeen(e.target.value)} aria-label="Proveedores vistos"
            title="Filtra por el número de proveedores que vimos vendiéndolo">
            {SEEN_OPTIONS.filter(([v]) => v === '' || Number(v) <= Number(maxSup)).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          {(data?.type_version || typeKind) && (
            <select value={typeKind} onChange={(e) => setTypeKind(e.target.value)} aria-label="Tipo de producto"
              title="Productos héroe (una función distintiva que se vende sola) o de tipos de catálogo (muchos modelos intercambiables: relojes, camisetas, bolsos…)">
              {TYPE_KIND_OPTIONS.map(([v, l]) => <option key={v} value={v}>Tipos: {l}{kindCountLabel(v, data?.type_counts)}</option>)}
            </select>
          )}
          {data?.type_version && (
            <label className="v2-check" title="Cada tipo de catálogo (relojes, camisetas, bolsos…) ocupa una sola tarjeta con cuántos modelos y proveedores tiene">
              <input type="checkbox" checked={groupCatalog} onChange={(e) => setGroupCatalog(e.target.checked)} />agrupar tipos de catálogo</label>
          )}
          {(data?.type_version || typeLevel) && (
            <select value={typeLevel} onChange={(e) => setTypeLevel(e.target.value)} aria-label="Competencia del tipo"
              title="Proveedores que venden productos del mismo tipo (título parecido), aunque no sean el mismo modelo: el cliente compara con todos">
              {TYPE_LEVEL_OPTIONS.map(([v, l]) => <option key={v} value={v}>Competencia del tipo: {l}{typeCountLabel(v, data?.type_counts)}</option>)}
            </select>
          )}
          <select value={xOrdering} onChange={(e) => setXOrdering(e.target.value)} aria-label="Orden">
            {EXPLORER_ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
          </select>
          <label className="v2-check" title="Descarta baratijas: precio del proveedor < $17.000, margen < 20 %, sin sugerido, sin stock, título genérico o sin foto">
            <input type="checkbox" checked={onlyValue} onChange={(e) => setOnlyValue(e.target.checked)} />solo con margen real</label>
          <label className="v2-check" title={`Muestra también los productos con hasta ${maxSup} proveedores vistos que no alcanzan la seguridad de la lista (80 %)`}>
            <input type="checkbox" checked={scopeAll} onChange={(e) => setScopeAll(e.target.checked)} />incluir los inseguros</label>
          <span className="nav-spacer" />
          {data && <span className="count-pill"><Users size={13} style={{ verticalAlign: '-2px' }} /> <b>{fmtN(data.count)}</b> {data.count === 1 ? noun[0] : noun[1]} · build <b>{data.build_version || '—'}</b></span>}
        </div>
      ) : (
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
      )}

      {err ? (
        <div className="empty-state">No se pudo consultar la API v2. {err}</div>
      ) : !data ? (
        <div className="loading"><div className="spinner" />Cargando ganadores…</div>
      ) : data.results.length === 0 ? (
        <div className="empty-state">
          <div className="big">Sin {noun[1]}</div>
          {explorer && !data.explorer_version
            ? 'Este build no se puntuó con el explorador por saturación (score_winners_v2 --explorer-only).'
            : data.build_version ? `Ningún ${noun[0]} coincide con los filtros.` : 'Todavía no hay ningún build v2. Ejecuta el clusterizador v2 o `py manage.py seed_v2_demo`.'}
        </div>
      ) : (
        <div className={`grid ${loading ? 'v2-dim' : ''}`}>
          {data.results.map((w) => (explorer && w.explorer
            ? <ExplorerCard key={w.winner_id} w={w} m={Number(maxSup)} onOpen={setOpen}
                onOpenGroup={(g) => setTypeGroup({ id: g.id, noun: g.noun, label: g.label })} />
            : <WinnerCard key={w.winner_id} w={w} onOpen={setOpen} />))}
        </div>
      )}
      <Pager data={data} page={page} setPage={setPage} />
      {open && <ClusterDrawer clusterId={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
