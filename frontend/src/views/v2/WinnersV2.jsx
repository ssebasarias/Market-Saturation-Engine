// "Ganadores v2": winner candidates with distinct-supplier saturation, uncertainty and verification status.
// A *winner* is a candidate (is_candidate). By default only candidates are listed; "ver todos los
// clústeres" shows every scored PRODUCT cluster with its tier (H-151).
// Saturation explorer (sat-v1, D-420): the chips "1 / hasta 2 / 3 / 4 proveedores" switch to the view "≤ m
// suppliers" with its own filters (safety, price position, cost, category) and cards.
// D-472 (a): the supplier's suggested price is inflated: the explorer leads with the cost and the price position among
// same-type products; the «ganancia» (suggested − cost) is an optional filter marked «según el proveedor».
// D-470: the initial view is the explorer with "hasta 2" preselected (same underlying set as the tester's
// list, D-397) — a dropshipper lands on a page that already speaks in "proveedores/margen/observado", not on
// the tester's raw candidate list. "Lista del tester" stays one chip-click away and keeps a direct URL
// (?vista=tester) for whoever already links to it (scripts, bookmarks, D-494 (1)).
import { MetaQueue } from './MetaProbe.jsx'
import { Fragment, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Search, Users, Trophy } from 'lucide-react'
import { fetchOverviewV2, fetchWinnersV2 } from '../../api.js'
import ClusterDrawer from './ClusterDrawer.jsx'
import {
  DEFAULT_MIN_MARGIN, EXPLORER_ORDERINGS, ExplorerCard, ORDEN_OPTIONS, ExplorerHelp, MarkupWarning, PriceAnomalyWarning, InvimaChip, MIN_MARGIN_OPTIONS, MIN_MARGIN_PCT_OPTIONS, MIN_P_OPTIONS,
  NivelHeader, NivelResumen, POSITION_OPTIONS, SEEN_OPTIONS, SupplierChips, TodosHelp, TYPE_LEVEL_OPTIONS, typeCountLabel,
  CONCEPT_LEVEL_OPTIONS, conceptCountLabel,
} from './SaturationExplorer.jsx'
import {
  BASES, BASIS_LABEL, CandidateBadge, DemoBanner, GATE_LABEL, Img, MultiSelect, PBar, Pager, STATUSES, STATUS_LABEL,
  StatusBadge, TIERS, TIER_LABEL, TierBadge, VigenciaBadge,
  dominioLabel, fmtN, marginPct, num, plural, priceRange, showStatus, useDebounced,
} from './shared.jsx'

const ORDERINGS = [
  ['score', 'Puntaje'],
  ['p_low', 'P(S≤2)'],
  ['rank', 'Rank'],
  ['suppliers', 'Menos proveedores'],
  ['margin', 'Margen s/ proveedor (no verificado)'],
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
          <PriceAnomalyWarning w={w} />
          <InvimaChip w={w} />
          <VigenciaBadge w={w} />
          {w.is_candidate && w.is_deliverable === false && (w.gate_failed || []).length > 0 && (
            <span className="chip v2-muted" title="Reglas de la compuerta de valor (ranking-v2) que lo excluyen">
              excluido: {w.gate_failed.map((c) => GATE_LABEL[c] || c).join(', ')}
            </span>
          )}
        </div>
        <PBar p={w.p_low_saturation} upper={w.s_upper90} />
        <div className="meta">
          <span className="price v2-price">{priceRange(w.price_min, w.price_max)}</span>
          <span className="chip margin" title="Sale del precio sugerido del proveedor: no verificado, suele estar inflado (D-472)">{marginPct(w.margin_est)} margen s/ proveedor</span>
        </div>
        <div className="v2-card-foot">
          {/* D-472 (b): la categoría de Dropi (category_primary, ≈ 98.5 % de cobertura) manda sobre
              dominio_uso (taxonomía LLM de concept-v2, cobertura ≈ 5 %, H-515). */}
          <span>{w.category_primary || dominioLabel(w.dominio_uso) || 'sin categoría'}</span>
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
  // D-472 (b): categoría de Dropi limpia del clúster (cluster.category_primary), varios valores a
  // la vez ("elegir varias"). Solo se usa en el explorador; la lista del tester sigue con `dominio`.
  const [categoria, setCategoria] = useState([])
  const categoriaParam = categoria.join(',')
  const [ordering, setOrdering] = useState('score')
  const [candidate, setCandidate] = useState(true) // default: winners = candidates only (H-151)
  const [deliverable, setDeliverable] = useState(false) // ranking-v2 value gate (D-230)
  const [page, setPage] = useState(1)
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [loading, setLoading] = useState(true)
  const [open, setOpen] = useState(null)
  const [searchParams, setSearchParams] = useSearchParams()
  // saturation explorer (D-420): '' = the tester's list; '1'…'4' = the view "≤ m suppliers"; 'todos' = every
  // PRODUCT cluster with the value gate evaluated, grouped by saturation level (D-530…D-534, sat-v1 §15).
  // D-530: default 'todos' (the owner, 28 sep 10:20 — "que se muestren todos... primero los mejores... hasta
  // llegar a los que ya son descartables"); ?vista=tester / ?vista=1…4 open those views directly.
  const [maxSup, setMaxSup] = useState(() => {
    const v = searchParams.get('vista')
    if (v === 'tester') return ''
    if (['1', '2', '3', '4'].includes(v)) return v
    return 'todos'
  })
  const setView = (v) => {
    setMaxSup(v); setSeen('')
    const keep = searchParams.get('orden') === 'exito' ? { orden: 'exito' } : {}
    setSearchParams(v === '' ? { vista: 'tester' } : v === 'todos' ? keep : { vista: v, ...keep }, { replace: true })
  }
  // D-541 (propuesta): dentro de la misma seguridad, primero los conceptos que venden menos proveedores
  const [xOrdering, setXOrdering] = useState('score_concept')
  // Orden «éxito» exito-v0 (agente-exito, propuesta D-646): opcional; el defecto no cambia. ?orden=exito en la URL.
  const [orden, setOrdenState] = useState(() => (searchParams.get('orden') === 'exito' ? 'exito' : ''))
  const setOrden = (v) => {
    setOrdenState(v)
    const next = new URLSearchParams(searchParams)
    if (v) next.set('orden', v); else next.delete('orden')
    setSearchParams(next, { replace: true })
  }
  const exito = orden === 'exito'
  const [onlyValue, setOnlyValue] = useState(true) // "solo con valor": the value gate of the build (no trinkets)
  const [minP, setMinP] = useState('')
  const [minMargin, setMinMargin] = useState(DEFAULT_MIN_MARGIN)
  const [minMarginPct, setMinMarginPct] = useState('')
  const [maxPosition, setMaxPosition] = useState('') // D-472 (a): price position among same-type products
  const [minPrice, setMinPrice] = useState('')
  const [maxPrice, setMaxPrice] = useState('')
  const [seen, setSeen] = useState('')
  const [scopeAll, setScopeAll] = useState(false)
  const [typeLevel, setTypeLevel] = useState('') // competencia del tipo (D-505): '', 'low', 'low,mid', 'mid', 'high'
  // competencia por concepto (D-535): '', 'low', 'low,mid', 'low,mid,high', 'saturated', 'unknown'
  const [conceptLevel, setConceptLevel] = useState('')
  // D-473: one card per catalogue type group (default on), héroe / catálogo filter, and the models of one group
  // D-515: the winners are «héroe» products; the catalogue types have their own page (/v2/catalogo). «incluir tipos de
  // catálogo» shows them here too, one card per type group
  const [withCatalog, setWithCatalog] = useState(false)
  // tipo-v2 (agente-catalogo-2): repuestos, agroquímicos e insumos B2B (type_kind «insumo») fuera por defecto
  const [withInsumo, setWithInsumo] = useState(false)
  const [typeGroup, setTypeGroup] = useState(null) // {id, noun, label}
  // D-530: "todos" muestra hasta los descartables por diseño (el dueño quiere ver el rango completo); este
  // interruptor los oculta (gate_passed aprobado: igual que "solo con valor" del explorador por m).
  const [hideDescartable, setHideDescartable] = useState(false)
  // Vigencia del censo vig-v1 (H-544, agente-vigencia, propuesta): oculta los "sin_ver_censo" (ningún paso
  // reciente del censo de Dropi vio el representante; ≈ 60 % de una muestra por ID ya no existía).
  const [hideNoVistos, setHideNoVistos] = useState(false)
  const [counts, setCounts] = useState(null)
  const dq = useDebounced(q)
  const dMinPrice = useDebounced(minPrice, 500)
  const dMaxPrice = useDebounced(maxPrice, 500)
  const todos = maxSup === 'todos'
  const explorer = maxSup !== '' && !todos

  useEffect(() => { fetchOverviewV2().then(setOv).catch(() => setOv(null)) }, [])
  useEffect(() => { setPage(1) }, [dq, status, basis, tier, dominio, categoriaParam, ordering, candidate, deliverable,
    maxSup, xOrdering, onlyValue, minP, minMargin, minMarginPct, maxPosition, dMinPrice, dMaxPrice, seen, scopeAll,
    typeLevel, conceptLevel, withCatalog, withInsumo, typeGroup, hideDescartable, hideNoVistos, orden])
  useEffect(() => {
    // Cancel the previous request: a slower answer (or the 404 of page N with new filters, before the
    // page resets to 1) must not overwrite the newer one (H-195).
    const ctrl = new AbortController()
    setLoading(true)
    const params = todos
      ? {
          // D-530: sin max_suppliers (cada clúster lleva su propio nivel); 48/página, orden por defecto "nivel".
          scope: 'todos', q: dq, categoria: categoriaParam, page_size: 48,
          min_price: dMinPrice === '' ? undefined : Number(dMinPrice), max_price: dMaxPrice === '' ? undefined : Number(dMaxPrice),
          max_position: maxPosition, suppliers: seen,
          type_group: typeGroup ? typeGroup.id : undefined,
          exclude_catalog: !withCatalog && !typeGroup ? 1 : undefined,
          group_catalog: withCatalog && !typeGroup ? 1 : undefined,
          include_insumo: withInsumo && !withCatalog && !typeGroup ? 1 : undefined,
          exclude_insumo: !withInsumo && withCatalog && !typeGroup ? 1 : undefined,
          concept_level: conceptLevel || undefined,
          deliverable: hideDescartable ? 1 : undefined,
          vigentes: hideNoVistos ? 1 : undefined, orden: exito ? 'exito' : undefined, page,
        }
      : explorer
      ? {
          max_suppliers: maxSup, q: dq, categoria: categoriaParam, ordering: xOrdering,
          deliverable: onlyValue ? 1 : undefined,
          min_p: minP, min_margin: minMargin, min_margin_pct: minMarginPct, max_position: maxPosition,
          min_price: dMinPrice === '' ? undefined : Number(dMinPrice), max_price: dMaxPrice === '' ? undefined : Number(dMaxPrice),
          suppliers: seen, scope: scopeAll ? 'all' : undefined, type_level: typeLevel || undefined,
          concept_level: conceptLevel || undefined,
          type_group: typeGroup ? typeGroup.id : undefined,
          exclude_catalog: !withCatalog && !typeGroup ? 1 : undefined,
          group_catalog: withCatalog && !typeGroup ? 1 : undefined,
          include_insumo: withInsumo && !withCatalog && !typeGroup ? 1 : undefined,
          exclude_insumo: !withInsumo && withCatalog && !typeGroup ? 1 : undefined,
          vigentes: hideNoVistos ? 1 : undefined, orden: exito ? 'exito' : undefined, page,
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
  }, [dq, status, basis, tier, dominio, categoriaParam, ordering, candidate, deliverable, page, explorer, todos, maxSup,
    xOrdering, onlyValue, minP, minMargin, minMarginPct, maxPosition, dMinPrice, dMaxPrice, seen, scopeAll,
    typeLevel, conceptLevel, withCatalog, withInsumo, typeGroup, hideDescartable, hideNoVistos, orden])

  // Chip counts (meta.explorer_counts) with the explorer's value filters, in both modes: one small request
  // (not for "todos": it has its own meta.nivel_resumen, fetched with the main list — no max_suppliers to send).
  useEffect(() => {
    if (todos) { setCounts(null); return }
    const ctrl = new AbortController()
    fetchWinnersV2({
      max_suppliers: maxSup || 1, page_size: 1, min_margin: minMargin, min_margin_pct: minMarginPct, max_position: maxPosition,
      min_price: dMinPrice === '' ? undefined : Number(dMinPrice), max_price: dMaxPrice === '' ? undefined : Number(dMaxPrice),
      categoria: explorer ? categoriaParam : undefined, type_level: explorer && typeLevel ? typeLevel : undefined,
      concept_level: explorer && conceptLevel ? conceptLevel : undefined,
      exclude_catalog: explorer && !withCatalog ? 1 : undefined,
      include_insumo: explorer && withInsumo && !withCatalog ? 1 : undefined,
      exclude_insumo: explorer && !withInsumo && withCatalog ? 1 : undefined,
    }, { signal: ctrl.signal })
      .then((d) => { if (!ctrl.signal.aborted) setCounts(d.explorer_counts || null) })
      .catch(() => {})
    return () => ctrl.abort()
  }, [maxSup, explorer, todos, minMargin, minMarginPct, maxPosition, dMinPrice, dMaxPrice, categoriaParam, typeLevel,
    conceptLevel, withCatalog, withInsumo])

  const byStatus = (candidate ? ov?.winners?.candidates_by_status : ov?.winners?.by_status) || {}
  const noun = (todos || explorer) ? ['producto', 'productos'] : candidate ? ['ganador', 'ganadores'] : ['clúster', 'clústeres']
  const hasExplorer = !!(data?.explorer_version || counts)

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">v2 · proveedores distintos · incertidumbre explícita</div>
        <h1>Ganadores v2</h1>
        <p>Cada tarjeta es un <b>clúster de producto</b> (el mismo artículo físico entre proveedores). La saturación se mide en
          <b> proveedores distintos</b> con listados vendibles, no en listados: la tarjeta dice «proveedores vistos», nunca
          «verificados». Por defecto ves <b>todos, de menos a más saturados</b>: primero los de casi seguro 1 proveedor,
          bajando por nivel hasta los descartables — sin límite de 20 o 50, paginado. «Lista del tester» y las vistas por
          número máximo de proveedores siguen un chip más allá.</p>
      </div>

      <DemoBanner build={ov?.build_version} isDemo={ov?.is_demo} />

      {(hasExplorer || explorer || todos) && (
        <SupplierChips value={maxSup} counts={counts} onlyValue={explorer ? onlyValue : true} onChange={setView} />
      )}
      {explorer && <ExplorerHelp m={Number(maxSup)} />}
      {todos && <TodosHelp />}
      {(todos || explorer) && <MetaQueue />}
      {(explorer || todos) && typeGroup && (
        <div className="sx-group-banner">
          Viendo los modelos del tipo de catálogo <b>«{typeGroup.noun}»</b>{typeGroup.label ? <> (como «{typeGroup.label}»)</> : null}
          <button type="button" className="v2-link" onClick={() => setTypeGroup(null)}>✕ volver a la lista</button>
        </div>
      )}
      {todos && !exito && <NivelResumen resumen={data?.nivel_resumen} page={page} onJump={setPage} />}
      {(todos || explorer) && exito && (
        <div className="sx-group-banner sx-exito-banner">
          Orden <b>«éxito»</b> (propuesta): primero lo que más probablemente dirías que vendes, según tus votos del
          Tinder de productos (categoría, vendibilidad y tipo). Solo reordena lo que ya pasa los filtros: 1–4
          proveedores vistos, compuerta de valor aprobada{!withCatalog ? ', sin tipos de catálogo' : ''}{!withInsumo ? ' ni insumos' : ''}.
          {data && !data.exito_version && <> Este build todavía no tiene el puntaje (score_exito).</>}
          <button type="button" className="v2-link" onClick={() => setOrden('')}>✕ volver al orden por defecto</button>
        </div>
      )}

      {todos ? (
        <div className="toolbar v2-toolbar sx-toolbar">
          <label className="v2-search"><Search size={15} />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar producto…" />
          </label>
          <select value={orden} onChange={(e) => setOrden(e.target.value)} aria-label="Orden de la lista"
            title="«Éxito» (propuesta): ordena por la probabilidad de que digas «sí, lo vendería», aprendida de tus votos. Solo reordena lo que ya pasa los filtros (1–4 proveedores, con valor, sin catálogo ni insumos)">
            {ORDEN_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <MultiSelect
            ariaLabel="Categoría"
            placeholder="Todas las categorías"
            emptyLabel="Este build todavía no tiene categorías calculadas"
            value={categoria}
            onChange={setCategoria}
            options={(ov?.categorias || []).map((c) => ({
              value: c.category_primary, label: c.category_primary, count: c.n_winners,
            }))}
          />
          <select value={maxPosition} onChange={(e) => setMaxPosition(e.target.value)} aria-label="Precio frente a parecidos"
            title="Posición del costo entre productos parecidos de otros proveedores (necesita un build con ranking-v4)">
            {POSITION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <label className="sx-price" title="Costo: lo que te cobra el proveedor, en pesos">
            Costo
            <input type="number" min="0" step="1000" inputMode="numeric" value={minPrice} placeholder="desde"
              onChange={(e) => setMinPrice(e.target.value)} aria-label="Precio mínimo" />
            <input type="number" min="0" step="1000" inputMode="numeric" value={maxPrice} placeholder="hasta"
              onChange={(e) => setMaxPrice(e.target.value)} aria-label="Precio máximo" />
          </label>
          <select value={seen} onChange={(e) => setSeen(e.target.value)} aria-label="Proveedores vistos"
            title="Filtra por el número de proveedores que vimos vendiéndolo">
            {SEEN_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          {data?.type_version && (
            <label className="v2-check" title="Por defecto la lista solo tiene productos héroe; los tipos de catálogo (relojes, camisetas, bolsos… muchos modelos intercambiables) están en «Catálogo por tipo». Marcado: también aparecen aquí, una tarjeta por tipo">
              <input type="checkbox" checked={withCatalog} onChange={(e) => setWithCatalog(e.target.checked)} />incluir tipos de catálogo
              {!withCatalog && data?.type_counts?.kind_catalog > 0 && <span className="v2-muted"> ({fmtN(data.type_counts.kind_catalog)} fuera)</span>}</label>
          )}
          {data?.type_version && (data?.type_counts?.kind_insumo > 0 || withInsumo) && (
            <label className="v2-check" title="Repuestos de una máquina o de un modelo de moto, agroquímicos y veterinarios, materiales a granel y componentes eléctricos: productos que compra un negocio o un técnico, no un cliente final (tipo-v2). Por defecto no salen; marcado: también aparecen aquí">
              <input type="checkbox" checked={withInsumo} onChange={(e) => setWithInsumo(e.target.checked)} />incluir insumos y repuestos
              {!withInsumo && data?.type_counts?.kind_insumo > 0 && <span className="v2-muted"> ({fmtN(data.type_counts.kind_insumo)} fuera)</span>}</label>
          )}
          {(data?.concept_version || conceptLevel) && (
            <select value={conceptLevel} onChange={(e) => setConceptLevel(e.target.value)} aria-label="Proveedores del concepto"
              title="Proveedores que venden el concepto buscándolo como un dropshipper en Dropi (tipo de producto + lo que lo hace único, con sinónimos), en todo el catálogo">
              {CONCEPT_LEVEL_OPTIONS.map(([v, l]) => <option key={v} value={v}>Concepto: {l}{conceptCountLabel(v, data?.concept_counts)}</option>)}
            </select>
          )}
          <label className="v2-check" title="Oculta 'descartable' (compuerta de valor fallida o muy saturado, ≥ 5 proveedores vistos o sin evaluar): deja solo lo que pasa la compuerta">
            <input type="checkbox" checked={hideDescartable} onChange={(e) => setHideDescartable(e.target.checked)} />ocultar descartables</label>
          <label className="v2-check" title="Ningún paso reciente del censo del catálogo de Dropi vio estos productos desde el corte de vig-v1: puede que ya no estén publicados (H-544)">
            <input type="checkbox" checked={hideNoVistos} onChange={(e) => setHideNoVistos(e.target.checked)} />ocultar los que no vimos en el último censo</label>
          <span className="nav-spacer" />
          {data && <span className="count-pill"><Users size={13} style={{ verticalAlign: '-2px' }} /> <b>{fmtN(data.count)}</b> {data.count === 1 ? noun[0] : noun[1]} · build <b>{data.build_version || '—'}</b></span>}
        </div>
      ) : explorer ? (
        <div className="toolbar v2-toolbar sx-toolbar">
          <label className="v2-search"><Search size={15} />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Buscar producto…" />
          </label>
          <MultiSelect
            ariaLabel="Categoría"
            placeholder="Todas las categorías"
            emptyLabel="Este build todavía no tiene categorías calculadas"
            value={categoria}
            onChange={setCategoria}
            options={(ov?.categorias || []).map((c) => ({
              value: c.category_primary, label: c.category_primary, count: c.n_winners,
            }))}
          />
          <select value={minP} onChange={(e) => setMinP(e.target.value)} aria-label="Seguridad mínima"
            title={`Probabilidad mínima de que lo vendan como máximo ${maxSup} proveedores`}>
            {MIN_P_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select value={maxPosition} onChange={(e) => setMaxPosition(e.target.value)} aria-label="Precio frente a parecidos"
            title="Posición del costo entre productos parecidos de otros proveedores (necesita un build con ranking-v4)">
            {POSITION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select value={minMargin} onChange={(e) => setMinMargin(e.target.value)} aria-label="Ganancia mínima según el proveedor"
            title="Sugerido del proveedor − costo. No verificado: el sugerido suele estar inflado (D-472)">
            {MIN_MARGIN_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <select value={minMarginPct} onChange={(e) => setMinMarginPct(e.target.value)} aria-label="Margen mínimo en porcentaje">
            {MIN_MARGIN_PCT_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <label className="sx-price" title="Costo: lo que te cobra el proveedor, en pesos">
            Costo
            <input type="number" min="0" step="1000" inputMode="numeric" value={minPrice} placeholder="desde"
              onChange={(e) => setMinPrice(e.target.value)} aria-label="Precio mínimo" />
            <input type="number" min="0" step="1000" inputMode="numeric" value={maxPrice} placeholder="hasta"
              onChange={(e) => setMaxPrice(e.target.value)} aria-label="Precio máximo" />
          </label>
          <select value={seen} onChange={(e) => setSeen(e.target.value)} aria-label="Proveedores vistos"
            title="Filtra por el número de proveedores que vimos vendiéndolo">
            {SEEN_OPTIONS.filter(([v]) => v === '' || Number(v) <= Number(maxSup)).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          {data?.type_version && (
            <label className="v2-check" title="Por defecto la lista solo tiene productos héroe; los tipos de catálogo (relojes, camisetas, bolsos… muchos modelos intercambiables) están en «Catálogo por tipo». Marcado: también aparecen aquí, una tarjeta por tipo">
              <input type="checkbox" checked={withCatalog} onChange={(e) => setWithCatalog(e.target.checked)} />incluir tipos de catálogo
              {!withCatalog && data?.type_counts?.kind_catalog > 0 && <span className="v2-muted"> ({fmtN(data.type_counts.kind_catalog)} fuera)</span>}</label>
          )}
          {data?.type_version && (data?.type_counts?.kind_insumo > 0 || withInsumo) && (
            <label className="v2-check" title="Repuestos de una máquina o de un modelo de moto, agroquímicos y veterinarios, materiales a granel y componentes eléctricos: productos que compra un negocio o un técnico, no un cliente final (tipo-v2). Por defecto no salen; marcado: también aparecen aquí">
              <input type="checkbox" checked={withInsumo} onChange={(e) => setWithInsumo(e.target.checked)} />incluir insumos y repuestos
              {!withInsumo && data?.type_counts?.kind_insumo > 0 && <span className="v2-muted"> ({fmtN(data.type_counts.kind_insumo)} fuera)</span>}</label>
          )}
          {(data?.concept_version || conceptLevel) && (
            <select value={conceptLevel} onChange={(e) => setConceptLevel(e.target.value)} aria-label="Proveedores del concepto"
              title="Proveedores que venden el concepto buscándolo como un dropshipper en Dropi (tipo de producto + lo que lo hace único, con sinónimos), en todo el catálogo">
              {CONCEPT_LEVEL_OPTIONS.map(([v, l]) => <option key={v} value={v}>Concepto: {l}{conceptCountLabel(v, data?.concept_counts)}</option>)}
            </select>
          )}
          {(data?.type_version || typeLevel) && (
            <select value={typeLevel} onChange={(e) => setTypeLevel(e.target.value)} aria-label="Competencia del tipo"
              title="Proveedores que venden productos del mismo tipo (título parecido), aunque no sean el mismo modelo: el cliente compara con todos">
              {TYPE_LEVEL_OPTIONS.map(([v, l]) => <option key={v} value={v}>Competencia del tipo: {l}{typeCountLabel(v, data?.type_counts)}</option>)}
            </select>
          )}
          <select value={exito ? 'exito' : xOrdering} aria-label="Orden"
            onChange={(e) => { if (e.target.value === 'exito') { setOrden('exito') } else { setOrden(''); setXOrdering(e.target.value) } }}>
            {EXPLORER_ORDERINGS.map(([v, l]) => <option key={v} value={v}>Orden: {l}</option>)}
            <option value="exito">Orden: éxito — lo que más probablemente venderías</option>
          </select>
          <label className="v2-check" title="Compuerta de valor del build. Con ranking-v4: sin costo, costo > $150.000, baratija (no cubre un pedido contraentrega), el doble o más que sus parecidos, sin stock, título genérico o sin foto">
            <input type="checkbox" checked={onlyValue} onChange={(e) => setOnlyValue(e.target.checked)} />solo con valor</label>
          <label className="v2-check" title={`Muestra también los productos con hasta ${maxSup} proveedores vistos que no alcanzan la seguridad de la lista (80 %)`}>
            <input type="checkbox" checked={scopeAll} onChange={(e) => setScopeAll(e.target.checked)} />incluir los inseguros</label>
          <label className="v2-check" title="Ningún paso reciente del censo del catálogo de Dropi vio estos productos desde el corte de vig-v1: puede que ya no estén publicados (H-544)">
            <input type="checkbox" checked={hideNoVistos} onChange={(e) => setHideNoVistos(e.target.checked)} />ocultar los que no vimos en el último censo</label>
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
          {(explorer || todos) && !data.explorer_version
            ? 'Este build no se puntuó con el explorador por saturación (score_winners_v2 --explorer-only).'
            : data.build_version ? `Ningún ${noun[0]} coincide con los filtros.` : 'Todavía no hay ningún build v2. Ejecuta el clusterizador v2 o `py manage.py seed_v2_demo`.'}
        </div>
      ) : (
        <div className={`grid ${loading ? 'v2-dim' : ''}`}>
          {data.results.map((w, i) => (
            <Fragment key={w.winner_id}>
              {todos && !exito && (i === 0 || data.results[i - 1].nivel !== w.nivel) && <NivelHeader label={w.nivel_label} />}
              {(explorer && w.explorer) || todos
                ? <ExplorerCard w={w} m={todos ? null : Number(maxSup)} onOpen={setOpen} showExito={exito}
                    onOpenGroup={(g) => setTypeGroup({ id: g.id, noun: g.noun, label: g.label })} />
                : <WinnerCard w={w} onOpen={setOpen} />}
            </Fragment>
          ))}
        </div>
      )}
      <Pager data={data} page={page} setPage={setPage} />
      {open && <ClusterDrawer clusterId={open} onClose={() => setOpen(null)} />}
    </div>
  )
}
