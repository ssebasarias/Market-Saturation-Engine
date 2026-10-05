// Explorador por saturación (sat-v1, D-420…D-429; docs/ui-v2.md §«Explorador por saturación»).
// "Pocos proveedores" es relativo: cada dropshipper elige cuántos acepta como máximo (1, 2, 3 o 4) y la lista muestra
// los productos que, con alta probabilidad, venden como mucho esos proveedores, con su costo, su posición de precio
// frente a productos parecidos y un puntaje. D-472 (a): el precio sugerido del proveedor (y la «ganancia» que sale de
// él) suele estar inflado: se muestra como dato secundario «no verificado» y ya no es filtro ni orden por defecto.
import { Users, ShieldCheck, TrendingUp, Package, Info, Star, AlertTriangle, Layers, LayoutGrid, Search, Tag, Store } from 'lucide-react'
import { MetaProbe } from './MetaProbe.jsx'
import { Img, fmtN, money, pct, plural, dominioLabel, GATE_LABEL, VigenciaBadge } from './shared.jsx'

export const MAX_SUPPLIERS = [1, 2, 3, 4]

// D-541 (propuesta): por defecto, dentro de la misma seguridad, primero los conceptos que venden menos proveedores
export const EXPLORER_ORDERINGS = [
  ['score_concept', 'Puntaje, menos proveedores del concepto primero'],
  ['score_m', 'Puntaje (seguridad, precio, señales)'],
  ['score_type', 'Puntaje, menos competencia del tipo primero'],
  ['concept', 'Menos proveedores del concepto'],
  ['type', 'Menos competencia del tipo'],
  ['p_m', 'Más seguro'],
  ['position', 'Más barato frente a parecidos'],
  ['cost', 'Costo más bajo'],
  ['demand', 'Señal de demanda'],
  ['margin_abs', 'Ganancia según el proveedor (no verificada)'],
]

export const MIN_P_OPTIONS = [['', 'Seguridad: la de la lista (≥ 80 %)'], ['0.9', 'Seguridad ≥ 90 %'], ['0.95', 'Seguridad ≥ 95 %'], ['0.99', 'Seguridad ≥ 99 %']]
// D-472 (a): la ganancia sale del precio sugerido del proveedor, que suele estar inflado; ya no se filtra por ella
// por defecto (antes ≥ $20.000, D-393). Queda como filtro opcional, marcado «según el proveedor».
export const DEFAULT_MIN_MARGIN = ''
export const MIN_MARGIN_OPTIONS = [['', 'Ganancia s/ proveedor: cualquiera'], ['20000', 'Ganancia s/ proveedor ≥ $20.000'], ['40000', 'Ganancia s/ proveedor ≥ $40.000'], ['80000', 'Ganancia s/ proveedor ≥ $80.000']]
export const MIN_MARGIN_PCT_OPTIONS = [['', 'Margen s/ proveedor: cualquiera'], ['0.3', 'Margen s/ proveedor ≥ 30 %'], ['0.5', 'Margen s/ proveedor ≥ 50 %']]
// D-472 (a): posición de precio entre productos parecidos de otros proveedores (0 = el más barato)
export const POSITION_OPTIONS = [['', 'Precio frente a parecidos: cualquiera'], ['0.2', 'Entre el 20 % más barato'], ['0.4', 'Entre el 40 % más barato'], ['0.6', 'Entre el 60 % más barato']]
export const SEEN_OPTIONS = [['', 'Proveedores vistos: cualquiera'], ['1', 'Vistos: 1'], ['2', 'Vistos: 2'], ['3', 'Vistos: 3'], ['4', 'Vistos: 4']]

// Competencia del tipo tipo-v1 (D-505…D-506): proveedores que venden productos del mismo tipo, no del mismo modelo.
export const TYPE_LEVEL_LABEL = { low: 'baja', mid: 'media', high: 'alta' }
export const TYPE_LEVEL_OPTIONS = [['', 'cualquiera'], ['low', 'baja (≤ 10)'], ['low,mid', 'baja o media (≤ 40)'], ['mid', 'media (11–40)'], ['high', 'alta (> 40)']]

// Competencia por concepto concepto-v1 (D-535, D-540…D-544): proveedores que venden lo que un dropshipper buscaría
// en Dropi («pasta dental hidroxiapatita»), en todo el catálogo, aunque estén en otros clústeres o con otra marca.
export const CONCEPT_LEVEL_LABEL = { low: '≤ 3', mid: '4–6', high: '7–12', saturated: '> 12' }
export const CONCEPT_LEVEL_OPTIONS = [['', 'cualquiera'], ['low', '≤ 3 proveedores'], ['low,mid', '≤ 6 proveedores'],
  ['low,mid,high', '≤ 12 proveedores'], ['saturated', 'saturado (> 12)'], ['unknown', 'sin determinar']]

// «Buscando "pasta dental hidroxiapatita" en Dropi hay 13 proveedores»
export function ConceptLine({ c, long = false }) {
  if (!c) return null
  const q = (c.queries || [])[0] || c.noun || ''
  const others = (c.queries || []).slice(1)
  const n = c.suppliers
  const who = `${fmtN(n)} ${n === 1 ? 'proveedor' : 'proveedores'}`
  if (c.use_mismatch) {
    // D-562 (agente-marca): el concepto está concurrido, pero los que se cuentan no lo venden para el uso de este
    // producto (una bolsa térmica para cólicos frente a peluches de juguete): no entierra la tarjeta ni cambia su nivel
    const use = (c.use_words || []).join(' ')
    const nu = c.use_suppliers
    return (
      <div className="sx-concept use" title={`Buscando «${q}» hay ${who}, pero solo ${fmtN(nu)} lo venden para «${use}». Se cuenta como competencia media: ni sube la tarjeta ni la entierra.`}>
        <Search size={13} /><span>Concepto concurrido, <b>uso distinto</b><span className="v2-muted"> · «{q}» {fmtN(n)}; para «{use}» {fmtN(nu)}</span></span>
      </div>
    )
  }
  if (!c.level) {
    return (
      <div className="sx-concept" title={`El título es un nombre o una marca: no reconocimos qué producto es, así que no sabemos cuántos venden algo equivalente. Buscando «${q}» hay ${who}.`}>
        <Search size={13} /><span>Concepto <b>sin determinar</b>{q && <span className="v2-muted"> · buscando «{q}» hay {who}</span>}</span>
      </div>
    )
  }
  const tip = `Búsquedas de un dropshipper en Dropi: ${(c.queries || []).map((x) => `«${x}»`).join(', ')}. `
    + `${who} venden este concepto en todo el catálogo (misma función y mismo gancho, de cualquier marca)`
    + (c.clusters > 1 ? `, repartidos en ${fmtN(c.clusters)} productos distintos de la lista.` : '.')
    + ' ≤ 3: poca competencia; 4–6: media; 7–12: alta; > 12: saturado.'
  return (
    <div className={`sx-concept ${c.level}`} title={tip}>
      <Search size={13} />
      <span>Buscando «{q}» en Dropi hay <b>{who}</b>
        {c.clusters > 1 && <span className="v2-muted"> en {fmtN(c.clusters)} productos</span>}
        {long && others.length > 0 && <span className="v2-muted"> · también: {others.map((x) => `«${x}»`).join(', ')}</span>}
      </span>
    </div>
  )
}

// Google Trends tr-v1 (agente-tendencias, D-620…D-624): «Google Trends (CO, 12 m): interés 42 · ↑ 35 % en 3 meses ·
// pico en diciembre». Interés = 100 × búsquedas de la consulta / búsquedas del ancla fija en los mismos 12 meses
// (comparable entre productos). Solo informa: no cambia el orden (D-623).
export const MONTHS_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre',
  'octubre', 'noviembre', 'diciembre']
const NEED_LABEL = { necesidad: 'necesidad', producto_marca: 'producto o marca', precio: 'precio', compra: 'dónde comprar' }

function signedPct(x) {
  const v = Math.round(x * 100)
  return `${v > 0 ? '↑' : v < 0 ? '↓' : '='} ${Math.abs(v)} %`
}

const MARKET_LABEL = {
  competitivo: 'con margen al precio de la competencia',
  margen_bajo: 'margen bajo al precio de la competencia',
  no_rentable: 'a la mediana de la competencia se pierde plata con estos supuestos',
  sin_competidores: 'sin competencia: precio por costos',
}

// Competidores reales comp-v0 (agente-competencia, propuesta): tiendas que ya venden el producto en Colombia, su
// precio, píxeles de anuncios y el precio sugerido con margen. Informativo: no cambia el orden.
export function MarketLine({ m, long = false }) {
  if (!m) return null
  const p = m.pricing || {}
  const a = p.assumptions || {}
  const cls = m.no_competitors ? 'low' : p.label === 'competitivo' ? 'low' : p.label === 'margen_bajo' ? 'mid' : 'high'
  const tip = [
    m.no_competitors
      ? 'No se hallaron tiendas que vendan este mismo producto en Colombia (búsqueda web + lectura de cada tienda): señal buena, producto nuevo.'
      : `Tiendas que ya venden este mismo producto en Colombia (título bge-m3 y foto): ${m.competitors.map((c) => `${c.domain} ${money(c.price)}${c.has_meta_pixel ? ' (píxel Meta)' : ''}`).join(', ')}.`,
    m.n_similar ? `${m.n_similar} tienda(s) más con un producto parecido, no confirmado.` : null,
    m.n_closed_stores ? `${m.n_closed_stores} tienda(s) halladas ya cerraron.` : null,
    p.at_competitor_median ? `A la mediana de la competencia (${money(p.at_competitor_median.price)}) el margen sería ${pct(p.at_competitor_median.margin_pct)} y la pauta aguanta un CPA de ${money(p.at_competitor_median.cpa_breakeven)}.` : null,
    p.suggested_price != null ? `Precio sugerido ${money(p.suggested_price)} con costo ${money(p.cost)}: utilidad ${money(p.profit_per_delivered)} por pedido entregado (${pct(p.margin_pct)}), CPA de equilibrio ${money(p.cpa_breakeven)}. Supuestos: flete ${money(a.freight_cop)}, CPA ${money(a.cpa_cop)}, entrega ${pct(a.delivery_rate)}, devolución ${money(a.return_cost_cop)}.` : null,
  ].filter(Boolean).join(' ')
  return (
    <div className={`sx-concept sx-market ${cls}`} title={tip}>
      <Store size={13} />
      <span>
        {m.no_competitors
          ? <><b>Sin competidores</b> hallados en tiendas</>
          : <>Competencia: <b>{plural(m.n_competitors, 'tienda', 'tiendas')}</b>
            {m.n_shopify > 0 && <span className="v2-muted"> ({m.n_shopify} Shopify)</span>}
            {' '}a <b>{m.price_min === m.price_max ? money(m.price_min) : `${money(m.price_min)}–${money(m.price_max)}`}</b></>}
        {m.n_meta_pixel > 0 && <> · <b className="sx-pixel">píxel Meta {m.n_meta_pixel}</b></>}
        {m.n_tiktok_pixel > 0 && <> · <b className="sx-pixel">TikTok {m.n_tiktok_pixel}</b></>}
        {p.suggested_price != null && <> · sugerido <b>{money(p.suggested_price)}</b> ({pct(p.margin_pct)} margen)</>}
        {long && p.label && <span className="v2-muted"> · {MARKET_LABEL[p.label] || p.label}</span>}
        {long && p.at_competitor_median && <span className="v2-muted"> · a {money(p.at_competitor_median.price)}: margen {pct(p.at_competitor_median.margin_pct)}, CPA máx. {money(p.at_competitor_median.cpa_breakeven)}</span>}
        {long && m.competitors?.length > 0 && (
          <ul className="sx-market-list">
            {m.competitors.map((c) => (
              <li key={c.url}><a href={c.url} target="_blank" rel="noreferrer">{c.domain}</a> {money(c.price)}
                {c.is_shopify && <span className="v2-muted"> · Shopify</span>}
                {c.has_meta_pixel && <span className="v2-muted"> · píxel Meta</span>}
                {c.has_tiktok_pixel && <span className="v2-muted"> · píxel TikTok</span>}
                <span className="v2-muted"> · «{(c.title || '').slice(0, 60)}»</span></li>
            ))}
          </ul>
        )}
      </span>
    </div>
  )
}

export function TrendsLine({ t, long = false }) {
  if (!t) return null
  const q = t.query
  const general = t.query_role === 'titulo' ? ' (título)' : ''
  if (t.status !== 'ok') {
    const why = t.status === 'sin_datos'
      ? `Google Trends no tiene búsquedas suficientes en Colombia para «${q}»: demasiado nicho para medirlo.`
      : `La consulta a Google Trends falló (se reintenta en la próxima corrida).`
    return (
      <div className="sx-concept sx-trends none" title={why}>
        <TrendingUp size={13} /><span>Google Trends (CO): <b>{t.status === 'sin_datos' ? 'sin búsquedas' : 'sin dato'}</b>
          <span className="v2-muted"> · «{q}»{general}</span></span>
      </div>
    )
  }
  const interest = t.interest == null ? null : t.interest < 1 ? '< 1' : fmtN(Math.round(t.interest))
  const peaks = (t.seasonal && t.season_peak_months?.length ? t.season_peak_months : t.peak_months_12m) || []
  const peak = peaks.slice(0, 2).map((m) => MONTHS_ES[m - 1]).join(' y ')
  const cls = t.slope_3m == null || t.sparse ? '' : t.slope_3m >= 0.15 ? 'up' : t.slope_3m <= -0.15 ? 'down' : ''
  const rising = (t.rising || []).slice(0, long ? 8 : 3)
  const needs = rising.filter((r) => r.need === 'necesidad')
  const tip = [
    `Google Trends, Colombia, últimos 12 meses, búsqueda «${q}»${general}.`,
    interest != null ? `Interés ${interest}: búsquedas frente a «${t.anchor}» = 100 en los mismos meses (comparable entre productos).` : null,
    t.slope_3m != null ? `Últimos 3 meses frente al promedio del año: ${signedPct(t.slope_3m)}.` : null,
    t.recent_yoy != null ? `Frente a los mismos 3 meses del año pasado: ${signedPct(t.recent_yoy)}.` : null,
    t.yoy != null ? `Último año frente al anterior: ${signedPct(t.yoy)}.` : null,
    t.seasonal ? `Estacional (5 años): pico en ${peak}.` : null,
    t.sparse ? 'Serie con muchas semanas en cero: la pendiente es poco fiable.' : null,
    rising.length ? `En ascenso: ${rising.map((r) => `«${r.query}» (${NEED_LABEL[r.need] || r.need})`).join(', ')}.` : null,
  ].filter(Boolean).join(' ')
  return (
    <div className={`sx-concept sx-trends ${cls}`} title={tip}>
      <TrendingUp size={13} />
      <span>Google Trends (CO, 12 m){general && <span className="v2-muted">{general}</span>}:
        {interest != null && <> interés <b>{interest}</b></>}
        {t.sparse
          ? <span className="v2-muted"> · búsquedas escasas (muchas semanas en cero)</span>
          : <>
            {t.slope_3m != null && <> · <b className="sx-trend-slope">{signedPct(t.slope_3m)}</b> en 3 meses</>}
            {peak && <> · pico en {peak}</>}
          </>}
        {needs.length > 0 && <span className="v2-muted"> · buscan «{needs[0].query}»</span>}
        {long && rising.length > 0 && (
          <span className="v2-muted"> · en ascenso: {rising.map((r) => `«${r.query}»`).join(', ')}</span>
        )}
      </span>
    </div>
  )
}

// D-560…D-564 (agente-marca): «Con el nombre «truly» hay 28 proveedores en el catálogo»: identidades que venden el
// producto con el mismo nombre propio o de modelo (listados coherentes con este, del mismo tipo y para el mismo uso).
export function BrandLine({ b }) {
  if (!b || !b.phrase || b.suppliers == null || (b.suppliers < 2 && !b.protected)) return null
  const n = b.suppliers
  const who = `${fmtN(n)} ${n === 1 ? 'proveedor' : 'proveedores'}`
  const cls = n >= 5 ? 'high' : n >= 3 ? 'mid' : 'low'
  const tip = `Proveedores con listados activos que llevan el nombre «${b.phrase}», parecidos a este producto (mismo tipo y mismo uso), la foto no se exige.`
    + (b.lexical_suppliers != null ? ` Con el nombre en cualquier producto: ${fmtN(b.lexical_suppliers)}.` : '')
    + (b.protected ? ' Otros venden el nombre en otro producto o para otro uso: no cuentan.' : '')
    + (b.raises_level ? ` Por eso la tarjeta sube de «${(b.level_without || '').replace('_', ' ')}».` : '')
  return (
    <div className={`sx-brand ${cls}`} title={tip}>
      <Tag size={13} />
      <span>Con el nombre «{b.phrase}» hay <b>{who}</b> en el catálogo
        {b.raises_level && <span className="v2-muted"> · sube de {(b.level_without || '').replace('_', ' ')}</span>}
      </span>
    </div>
  )
}

export function conceptCountLabel(value, counts) {
  if (!counts || value === '') return ''
  const n = value.split(',').reduce((a, k) => a + (counts[k] || 0), 0)
  return ` (${fmtN(n)})`
}

// Strip of a catalogue group on its representative card: «Tipo de catálogo «reloj»: 89 modelos de 23 proveedores · ver los 17»
export function CatalogStrip({ g, onOpenGroup }) {
  if (!g || g.kind !== 'catalog') return null
  const more = g.in_list != null && g.in_list > 1
  const open = (e) => { e.stopPropagation(); onOpenGroup?.(g) }
  return (
    <div className="sx-catalog" title={`Tipo de catálogo: muchos modelos intercambiables del mismo tipo (como camisetas de colores). ${fmtN(g.models)} modelos de ${fmtN(g.identities)} proveedores en el catálogo; se muestran agrupados para no ocupar la lista como si fueran productos únicos.`}>
      <LayoutGrid size={13} />
      <span>Tipo de catálogo «{g.noun}»: {fmtN(g.models)} modelos de {fmtN(g.identities)} proveedores</span>
      {more && onOpenGroup && (
        <span role="button" tabIndex={0} className="sx-catalog-open" onClick={open}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') open(e) }}>
          ver los {fmtN(g.in_list)} de esta lista
        </span>
      )}
    </div>
  )
}

export function typeCountLabel(value, counts) {
  if (!counts || value === '') return ''
  const n = value.split(',').reduce((a, k) => a + (counts[k] || 0), 0)
  return ` (${fmtN(n)})`
}

// "340 proveedores venden productos de este tipo": the product type (head noun + similar title), not the exact model
export function TypeLine({ t, long = false }) {
  if (!t) return null
  if (!t.noun) {
    return (
      <div className="sx-type" title="No reconocimos en el título el tipo de producto (marca, código o palabra rara): no sabemos cuántos venden productos de este tipo">
        <Layers size={13} /><span>Competencia del tipo <b>sin determinar</b></span>
      </div>
    )
  }
  const lvl = TYPE_LEVEL_LABEL[t.level] || '—'
  const what = `«${t.noun}» parecidos`
  const tip = `Competencia del tipo ${lvl}: ${fmtN(t.suppliers)} proveedores venden ${what} (mismo tipo de producto y título parecido, aunque no sea el mismo modelo)`
    + (t.noun_suppliers != null ? `; ${fmtN(t.noun_suppliers)} venden algún «${t.noun}».` : '.')
    + ' El cliente compara con todos ellos.'
  return (
    <div className={`sx-type ${t.level || ''}`} title={tip}>
      <Layers size={13} />
      <span>Competencia del tipo <b>{lvl}</b>: {fmtN(t.suppliers)} {t.suppliers === 1 ? 'proveedor vende' : 'proveedores venden'} {what}
        {long && t.noun_suppliers != null && <span className="v2-muted"> · {fmtN(t.noun_suppliers)} venden algún «{t.noun}»</span>}
      </span>
    </div>
  )
}

const SIGNAL_LABEL = { variable: 'variantes', verified_supplier: 'proveedor verificado', photos: '≥ 3 fotos', stock: 'stock ≥ 100', demand: 'demanda' }

// Chips «¿cuántos proveedores aceptas como máximo?». value 'todos' = la lista completa por nivel de saturación
// (D-530, vista inicial desde el 28 sep); value '' = la lista del tester (candidatos v1, ≤ 2).
export function SupplierChips({ value, onChange, counts, onlyValue, totalTodos }) {
  const n = (m) => {
    const c = counts?.[String(m)]
    if (!c) return null
    return onlyValue ? c.deliverable : c.view
  }
  return (
    <div className="sx-chips" role="radiogroup" aria-label="Máximo de proveedores">
      <span className="sx-chips-q">¿Cuántos proveedores aceptas como máximo?</span>
      <button type="button" role="radio" aria-checked={value === 'todos'} className={`sx-chip ${value === 'todos' ? 'on' : ''}`}
        onClick={() => onChange('todos')}
        title="Todos los productos con compuerta de valor evaluada, del menos al más saturado, en niveles: muy baja, baja, media, alta y descartable">
        <Layers size={13} />Todos (de menos a más saturados)
        {totalTodos != null && <span className="sx-chip-n">{fmtN(totalTodos)}</span>}
      </button>
      <button type="button" role="radio" aria-checked={value === ''} className={`sx-chip ${value === '' ? 'on' : ''}`}
        onClick={() => onChange('')} title="La lista de ganadores de siempre (candidatos con P(S≤2) alta): la que revisa el tester">
        Lista del tester
      </button>
      {MAX_SUPPLIERS.map((m) => (
        <button key={m} type="button" role="radio" aria-checked={value === String(m)}
          className={`sx-chip ${value === String(m) ? 'on' : ''}`} onClick={() => onChange(String(m))}
          title={`Productos que, con alta probabilidad, venden como mucho ${m} ${m === 1 ? 'proveedor' : 'proveedores'} en Dropi`}>
          <Users size={13} />{m === 1 ? '1 proveedor' : `hasta ${m}`}
          {n(m) != null && <span className="sx-chip-n">{fmtN(n(m))}</span>}
        </button>
      ))}
    </div>
  )
}

// D-530: resumen "Muy baja: N · Baja: N · …" arriba de la lista «todos», con salto directo a la página de cada
// nivel (meta.nivel_resumen: {nivel, etiqueta, n, pagina_inicio}).
export function NivelResumen({ resumen, page, onJump }) {
  if (!resumen || resumen.every((x) => !x.n)) return null
  return (
    <div className="sx-nivel-resumen" role="navigation" aria-label="Niveles de saturación">
      {resumen.map((x) => (
        <button key={x.nivel} type="button" disabled={!x.pagina_inicio}
          className={`sx-nivel-pill nivel-${x.nivel} ${x.pagina_inicio === page ? 'on' : ''}`}
          onClick={() => x.pagina_inicio && onJump(x.pagina_inicio)} title={`${x.etiqueta}: ${fmtN(x.n)} — ir a la página ${x.pagina_inicio ?? '—'}`}>
          <span className="sx-nivel-dot" />{x.etiqueta.replace(/\s*\(.*\)$/, '')}<b>{fmtN(x.n)}</b>
        </button>
      ))}
    </div>
  )
}

// Encabezado de sección dentro de la grilla «todos»: aparece antes de la primera tarjeta de cada nivel (D-530).
export function NivelHeader({ label }) {
  return (
    <div className="sx-nivel-header">
      <span>{label}</span>
    </div>
  )
}

// D-530: ayuda de la vista «todos, de menos a más saturados» (pedido del dueño, 28 sep 10:20).
export function TodosHelp() {
  return (
    <details className="sx-help">
      <summary><Info size={14} /> Cómo leer esta lista (todos, de menos a más saturados)</summary>
      <ul>
        <li>Cada nivel usa la misma <b>seguridad</b> del explorador (P(S ≤ m), «proveedores vistos» nunca
          «verificados»): <b>muy baja</b> = casi seguro 1 proveedor; <b>baja</b> = hasta 2; <b>media</b> = hasta
          3–4; <b>alta</b> = pasa la compuerta de valor pero lo más probable es que haya más de 4 proveedores;
          <b>descartable</b> = la compuerta de valor lo rechazó (precio, margen, stock, título o foto) o ya se ve
          muy saturado (5 o más proveedores vistos, o sin listados vendibles: el explorador no lo evaluó).</li>
        <li>Dentro de cada nivel, primero los conceptos que venden menos proveedores («buscando … en Dropi hay N»),
          luego los de menos competencia del tipo y luego el puntaje ★ (seguridad de su propia vista + valor +
          señales).</li>
        <li>«Todos» no es un límite de 20 o 50: trae cada clúster de producto del build con la compuerta de valor
          evaluada, paginado — usa el resumen de arriba para saltar directo a un nivel.</li>
        <li>Por defecto solo se listan productos <b>héroe</b> (no de catálogo); «incluir tipos de catálogo» los
          agrega, uno por tipo. «Ocultar descartables» deja solo lo que pasa la compuerta de valor.</li>
      </ul>
    </details>
  )
}

export function ExplorerHelp({ m }) {
  return (
    <details className="sx-help">
      <summary><Info size={14} /> Cómo leer cada tarjeta (hasta {m} {m === 1 ? 'proveedor' : 'proveedores'})</summary>
      <ul>
        <li><b>Proveedores vistos</b>: cuántos proveedores distintos venden este mismo producto en Dropi según nuestro catálogo
          (varias cuentas del mismo negocio cuentan como uno).</li>
        <li><b>Probable</b>: cuántos podría haber de verdad. No vemos todo Dropi (≈ 69 % del catálogo) y algunos parecidos
          no se pudieron confirmar; con 90 % de confianza el número real está en ese rango.</li>
        <li><b>Seguridad</b>: probabilidad de que en realidad lo vendan como máximo {m} {m === 1 ? 'proveedor' : 'proveedores'}.
          Solo salen productos con ≥ 80 % (y la lista entera, en promedio, ≥ 90 %).</li>
        <li><b>Costo</b>: lo que te cobra el proveedor. Es el único precio fiable: lo cobra de verdad.</li>
        <li><b>Parecidos</b>: lo que cobran <b>otros</b> proveedores por productos del mismo tipo (mediana de los productos
          con nombre parecido). «Más barato que el 80 % de 40 parecidos» quiere decir que puedes vender a un precio que
          otros no pueden igualar sin perder plata. Si cuesta menos de la mitad que sus parecidos no se compara (casi
          seguro es otro producto: más chico, otra calidad o un accesorio).</li>
        <li><b>Sugerido del proveedor (no verificado)</b> y la ganancia que saldría de él: los pone el proveedor y suelen
          estar inflados para que el producto parezca mejor (el sugerido varía más entre proveedores del mismo producto
          que el propio costo). Por eso no se usan para filtrar ni para ordenar; verifica el precio real de mercado.</li>
        <li><b>«Solo con valor»</b> aplica la compuerta de valor del build. Con <code>ranking-v4</code> descarta: sin costo,
          costo &gt; $150.000 (caro para contraentrega), baratijas (al precio que admite su tipo no alcanza para pagar un
          pedido contraentrega: ≈ $30.500 de flete, comisiones y pauta; salvo que ya se venda: ≥ 50 unidades rotadas),
          cuesta el doble o más que sus parecidos, sin stock, título genérico o sin foto. En builds anteriores la
          compuerta aún mira la ganancia del proveedor.</li>
        <li><b>«sugerido &gt; 5 × costo»</b>: el sugerido es más de 5 veces lo que cobra el proveedor: casi seguro está
          inflado (D-395).</li>
        <li><b>Puntaje ★</b> (ej. 5,43): el entero es la seguridad (5 = la más alta), el primer decimal el valor y el
          segundo las señales de producto establecido (variantes, proveedor verificado, ≥ 3 fotos, stock ≥ 100 y, con
          <code>ranking-v4</code>, demanda). Con <code>ranking-v4</code> el valor es el precio frente a parecidos (5 = entre
          el 20 % más barato, 3 = sin parecidos para comparar); en builds anteriores era la ganancia según el proveedor.</li>
        <li><b>Productos héroe y tipos de catálogo</b>: esta lista tiene productos <b>héroe</b> (una función distintiva
          que se vende sola). Relojes, camisetas, perfumes, bolsos, gorras… son tipos <b>de catálogo</b>: muchos modelos
          intercambiables (como camisetas verdes, rojas y azules); están en la página «Catálogo por tipo». Con «incluir
          tipos de catálogo» también aparecen aquí, una tarjeta por tipo («ver los N» abre sus modelos).</li>
        <li><b>Buscando «…» en Dropi hay N proveedores</b> (competencia por concepto): lo que harías tú antes de
          probar el producto. Buscamos el concepto (el tipo de producto + lo que lo hace único, con sinónimos, inglés y
          errores de escritura: «pasta dental hidroxiapatita», «hydroxyapatite») en todo el catálogo y contamos los
          proveedores que lo venden, aunque sean otra marca o estén en otra tarjeta. ≤ 3: poca competencia; 4–6: media;
          7–12: alta; más de 12: saturado. «Sin determinar»: el título es un nombre o una marca y no sabemos qué
          producto es. Por defecto la lista pone primero, dentro de la misma seguridad, los conceptos con menos
          proveedores.</li>
        <li><b>Competencia del tipo</b>: cuántos proveedores venden productos del <i>mismo tipo</i> con un título
          parecido (p. ej. otros relojes de dama), aunque no sean el mismo modelo. El cliente compara con todos ellos:
          baja ≤ 10 proveedores, media 11–40, alta &gt; 40. «Orden: puntaje, menos competencia del tipo primero» pone,
          dentro de la misma seguridad, primero los tipos menos comunes.</li>
        <li><b>Demanda</b>: dropshippers que separaron unidades del producto en un inventario propio y unidades que ya
          salieron. Es un indicio, no ventas confirmadas, y también significa más competencia entre dropshippers.</li>
      </ul>
    </details>
  )
}

// D-395: a suggested price above 5 × the supplier price is not excluded, but flagged
export function MarkupWarning() {
  return (
    <span className="chip sx-markup" title="Sugerido > 5 × el costo: casi seguro está inflado; verifica el precio de mercado antes de venderlo a ese precio">
      <AlertTriangle size={12} />sugerido &gt; 5 × costo
    </span>
  )
}

// precio-v1 (agente-insumos-2, H-672, propuesta): aviso pequeño de «precio anómalo»; solo informa, no ordena ni filtra
export function PriceAnomalyWarning({ w }) {
  const a = w?.price_anomaly
  if (!a) return null
  return (
    <span className="chip sx-markup" title={a.label}>
      <AlertTriangle size={12} />precio anómalo
    </span>
  )
}

// INVIMA invima-v0 (agente-invima, H-696, propuesta): chip del registro sanitario o la notificación del INVIMA que
// declara el listado de Dropi y su verificación en datos.gov.co. Solo informa; no ordena ni filtra.
export const INVIMA_CHIP = {
  verificado: { text: 'INVIMA ✓', cls: 'sx-invima-ok' },
  probable: { text: 'INVIMA probable', cls: 'sx-invima-prob' },
  declarado: { text: 'INVIMA declarado', cls: 'sx-invima-decl' },
  vencido: { text: 'INVIMA vencido', cls: 'sx-markup' },
}
export function InvimaChip({ w }) {
  const iv = w?.invima
  const c = iv && INVIMA_CHIP[iv.nivel]
  if (!c) return null
  const tip = [iv.por_que, iv.numero && `Registro ${iv.numero}`, iv.titular && `Titular: ${iv.titular}`,
    iv.vence && `Vence: ${iv.vence}`].filter(Boolean).join(' · ')
  return <span className={`chip ${c.cls}`} title={tip || c.text} data-testid="invima-chip"><ShieldCheck size={12} />{c.text}</span>
}

const pClass = (p) => (p == null ? '' : p >= 0.95 ? 'hi' : p >= 0.8 ? 'mid' : 'lo')

// D-472 (a): «más barato que el 80 % de 40 parecidos» (price_position = share of same-type products that are cheaper)
export function positionText(x) {
  if (x?.price_position == null) {
    if (x?.n_peers == null) return null
    // ranking-v4: under half the median of its title neighbours it is another product (smaller, other quality)
    if (x.n_peers >= 5 && x.price_ratio != null && x.price_ratio < 0.5) {
      return `cuesta menos de la mitad que ${fmtN(x.n_peers)} parecidos: probablemente otro producto, no se compara`
    }
    return `sin parecidos suficientes para comparar (${fmtN(x.n_peers)})`
  }
  const cheaperThan = 1 - x.price_position
  return cheaperThan >= 0.5
    ? `más barato que el ${pct(cheaperThan)} de ${fmtN(x.n_peers)} parecidos`
    : `más caro que el ${pct(x.price_position)} de ${fmtN(x.n_peers)} parecidos`
}

// Orden «éxito» exito-v0 (agente-exito, propuesta D-646): probabilidad estimada de que el dueño diga «sí, lo
// vendería» (votos del «Tinder de productos») y el porqué. Solo se muestra con ?orden=exito.
export const ORDEN_OPTIONS = [
  ['', 'Orden: de menos a más saturados (defecto)'],
  ['exito', 'Orden: éxito — lo que más probablemente venderías'],
]

function ExitoLine({ e }) {
  if (!e || e.score == null) return null
  return (
    <div className="sx-concept sx-exito"
      title="Orden «éxito» exito-v0 (propuesta): probabilidad estimada de que digas «sí, lo vendería», aprendida de tus votos del Tinder de productos (categoría, vendibilidad y tipo). Solo reordena lo que ya pasa los filtros.">
      <b>Éxito {Math.round(e.score)} %</b>{e.por_que ? <> · {e.por_que}</> : null}
    </div>
  )
}

export function ExplorerCard({ w, m, onOpen, onOpenGroup, nivelBadge, showExito }) {
  const x = w.explorer || {}
  // D-530 (vista «todos»): sin un m fijo, cada tarjeta lee la seguridad de su propia vista (view_m; 4 en «alta»,
  // que no tiene vista seleccionada). Las demás llamadas siguen pasando un m explícito (1…4), sin cambio.
  const effM = m ?? x.view_m ?? 4
  const p = x.p_le?.[String(effM)]
  const ci = x.s_ci90
  const failed = x.gate_failed || []
  const signals = Object.entries(x.signals || {}).filter(([, v]) => v).map(([k]) => SIGNAL_LABEL[k] || k)
  return (
    <div className="sx-card-wrap">
    <button className="card v2-card sx-card" onClick={() => onOpen(w.cluster_id)}>
      <div className="thumb">
        <Img src={w.image} alt={w.canonical_title} />
        {x.score_m != null && (
          <div className={`ws ${x.score_m >= 5 ? 'hot' : ''}`}
            title={`Puntaje: seguridad (entero), ${x.value_basis === 'price_position' ? 'precio frente a parecidos' : 'ganancia según el proveedor'} (1.er decimal), señales (2.º decimal)`}>
            <Star size={11} style={{ verticalAlign: '-1px' }} /> {x.score_m.toLocaleString('es-CO', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        )}
        {w.is_candidate && <div className="v2-rank" title="También está en la lista del tester (candidato ≤ 2)">tester</div>}
        {nivelBadge && !w.is_candidate && <div className={`v2-rank nivel-${w.nivel}`} title={w.nivel_label}>{nivelBadge}</div>}
      </div>
      <div className="body">
        <div className="title" title={w.canonical_title}>{w.canonical_title || 'Sin título'}</div>

        <div className="sx-sup" title={(w.supplier_names || []).join(' · ')}>
          <div className="sx-sup-n"><Users size={16} /><b>{fmtN(w.n_suppliers)}</b></div>
          <div className="sx-sup-txt">
            <div>{w.n_suppliers === 1 ? 'proveedor visto' : 'proveedores vistos'}
              {w.n_accounts != null && w.n_accounts > w.n_suppliers && <span className="v2-muted"> ({plural(w.n_accounts, 'cuenta', 'cuentas')})</span>}
            </div>
            {ci && <div className="v2-muted">probable: {ci[0] === ci[1] ? fmtN(ci[0]) : `${fmtN(ci[0])}–${fmtN(ci[1])}`} (90 %)</div>}
          </div>
        </div>

        {showExito && <ExitoLine e={w.exito} />}
        <CatalogStrip g={w.type_competition?.group} onOpenGroup={onOpenGroup} />
        <BrandLine b={w.brand_competition} />
        <ConceptLine c={w.concept_competition} />
        <TrendsLine t={w.trends} />
        <MarketLine m={w.market} />
        <TypeLine t={w.type_competition} />

        {x.p_le && (
          <div className="v2-pbar" title={`Probabilidad de que lo vendan como máximo ${effM} proveedores`}>
            <div className="v2-pbar-head">
              <ShieldCheck size={13} /><span>Seguridad ≤ {effM}</span>
              <b className={pClass(p)}>{p == null ? '—' : pct(p)}</b>
            </div>
            <div className="v2-pbar-track"><span className={pClass(p)} style={{ width: `${(p || 0) * 100}%` }} /></div>
          </div>
        )}

        {w.explorer ? (
          <>
            <div className="sx-money">
              <div className="sx-cost" title="Lo que te cobra el proveedor: el único precio fiable"><span className="v2-muted">Costo</span><b>{money(x.sale_price)}</b></div>
              <div title="Mediana de lo que cobran otros proveedores por productos parecidos (mismo tipo, por el nombre)">
                <span className="v2-muted">Parecidos</span><b>{money(x.peer_cost_median)}</b></div>
              <div className="sx-sugg" title="Precio de venta que sugiere el proveedor y la ganancia que saldría de él. No verificado: suele estar inflado; no se usa para filtrar ni ordenar">
                <span className="v2-muted">Sugerido proveedor*</span><b>{money(x.suggested_price)}</b>
                {x.margin_abs != null && <span className="v2-muted">* no verificado · ganarías {money(x.margin_abs)}</span>}</div>
            </div>
            {positionText(x) && (
              <div className={`sx-pos ${x.price_position != null && x.price_position < 0.4 ? 'good' : ''}`}>{positionText(x)}</div>
            )}
          </>
        ) : (
          // D-530: "alta"/"descartable" sin explorador — 0 o ≥ 5 proveedores observados, o sin listados vendibles.
          <div className="sx-pos" title="El explorador sat-v1 solo puntúa productos con 1 a 4 proveedores observados">
            sin evaluar por el explorador (0 o ≥ 5 proveedores vistos)
          </div>
        )}

        <div className="chips">
          {x.stock != null && <span className="chip" title="Unidades en stock (bodegas y variaciones)"><Package size={12} />{fmtN(x.stock)} u.</span>}
          {signals.length > 0 && <span className="chip" title={signals.join(' · ')}>{signals.length}/{Object.keys(x.signals || {}).length || 4} señales</span>}
          {x.demand_users > 0 && (
            <span className="chip sx-demand" title={`Dropshippers con el producto en un inventario propio; ${fmtN(x.demand_units)} unidades ya salieron. Indicio, no ventas; también es competencia.`}>
              <TrendingUp size={12} />{plural(x.demand_users, 'dropshipper', 'dropshippers')}
            </span>
          )}
          {w.markup_warning && <MarkupWarning />}
          <PriceAnomalyWarning w={w} />
          <InvimaChip w={w} />
          <VigenciaBadge w={w} />
          {failed.length > 0 && (
            <span className="chip v2-muted" title="Reglas de la compuerta de valor que no pasa">
              descartado: {failed.map((f) => GATE_LABEL[f] || f).join(', ')}
            </span>
          )}
        </div>
        <div className="v2-card-foot">
          {/* D-472 (b): la categoría de Dropi (category_primary, ≈ 98.5 % de cobertura) manda sobre
              dominio_uso (taxonomía LLM de concept-v2, cobertura ≈ 5 %, H-515). */}
          <span>{w.category_primary || dominioLabel(w.dominio_uso) || 'sin categoría'}</span>
          <span className="v2-muted">· {plural(w.n_listings, 'listado', 'listados')}</span>
        </div>
      </div>
    </button>
    {/* sonda de pauta en Meta (meta-v0, D-670…D-674): fuera del <button> de la tarjeta para que el formulario funcione */}
    <MetaProbe meta={w.meta} clusterId={w.cluster_id} buildVersion={w.build_version} />
    </div>
  )
}
