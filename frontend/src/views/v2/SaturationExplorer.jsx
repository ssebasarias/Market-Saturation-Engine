// Explorador por saturación (sat-v1, D-420…D-429; docs/ui-v2.md §«Explorador por saturación»).
// "Pocos proveedores" es relativo: cada dropshipper elige cuántos acepta como máximo (1, 2, 3 o 4) y la lista muestra
// los productos que, con alta probabilidad, venden como mucho esos proveedores, con su margen y un puntaje.
import { Users, ShieldCheck, TrendingUp, Package, Info, Star, AlertTriangle, Layers, LayoutGrid } from 'lucide-react'
import { Img, fmtN, money, pct, plural, dominioLabel, GATE_LABEL } from './shared.jsx'

export const MAX_SUPPLIERS = [1, 2, 3, 4]

export const EXPLORER_ORDERINGS = [
  ['score_m', 'Puntaje (seguridad, margen, señales)'],
  ['score_type', 'Puntaje, menos competencia del tipo primero'],
  ['type', 'Menos competencia del tipo'],
  ['p_m', 'Más seguro'],
  ['margin_abs', 'Más margen en pesos'],
  ['margin_pct', 'Más margen en %'],
  ['demand', 'Señal de demanda'],
  ['price', 'Precio más bajo'],
]

export const MIN_P_OPTIONS = [['', 'Seguridad: la de la lista (≥ 80 %)'], ['0.9', 'Seguridad ≥ 90 %'], ['0.95', 'Seguridad ≥ 95 %'], ['0.99', 'Seguridad ≥ 99 %']]
// D-393 (desarrollo): margen absoluto ≥ $20.000 por venta es el mínimo por defecto (ranking-v3); se puede subir
export const DEFAULT_MIN_MARGIN = '20000'
export const MIN_MARGIN_OPTIONS = [['20000', 'Ganancia ≥ $20.000'], ['30000', 'Ganancia ≥ $30.000'], ['40000', 'Ganancia ≥ $40.000'], ['60000', 'Ganancia ≥ $60.000'], ['80000', 'Ganancia ≥ $80.000']]
export const MIN_MARGIN_PCT_OPTIONS = [['', 'Margen %: cualquiera'], ['0.3', 'Margen ≥ 30 %'], ['0.4', 'Margen ≥ 40 %'], ['0.5', 'Margen ≥ 50 %']]
export const SEEN_OPTIONS = [['', 'Proveedores vistos: cualquiera'], ['1', 'Vistos: 1'], ['2', 'Vistos: 2'], ['3', 'Vistos: 3'], ['4', 'Vistos: 4']]

// Competencia del tipo tipo-v1 (D-505…D-506): proveedores que venden productos del mismo tipo, no del mismo modelo.
export const TYPE_LEVEL_LABEL = { low: 'baja', mid: 'media', high: 'alta' }
export const TYPE_LEVEL_OPTIONS = [['', 'cualquiera'], ['low', 'baja (≤ 10)'], ['low,mid', 'baja o media (≤ 40)'], ['mid', 'media (11–40)'], ['high', 'alta (> 40)']]

// D-473: type groups «de catálogo» (many interchangeable models: watches, t-shirts, bags…) vs «héroe» (a distinctive product)
export const TYPE_KIND_OPTIONS = [['', 'todos'], ['hero', 'solo productos héroe'], ['catalog', 'solo de catálogo']]

export function kindCountLabel(value, counts) {
  if (!counts || value === '') return ''
  return ` (${fmtN(counts[`kind_${value}`] || 0)})`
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

const SIGNAL_LABEL = { variable: 'variantes', verified_supplier: 'proveedor verificado', photos: '≥ 3 fotos', stock: 'stock ≥ 100' }

// Chips «¿cuántos proveedores aceptas como máximo?». value '' = la lista del tester (candidatos v1, ≤ 2).
export function SupplierChips({ value, onChange, counts, onlyValue }) {
  const n = (m) => {
    const c = counts?.[String(m)]
    if (!c) return null
    return onlyValue ? c.deliverable : c.view
  }
  return (
    <div className="sx-chips" role="radiogroup" aria-label="Máximo de proveedores">
      <span className="sx-chips-q">¿Cuántos proveedores aceptas como máximo?</span>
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
        <li><b>Costo / sugerido / ganancia</b>: lo que te cobra el proveedor, el precio de venta que él sugiere y la
          diferencia por venta (antes de flete y pauta). El sugerido lo pone el proveedor: verifícalo.</li>
        <li><b>Ganancia mínima</b>: por defecto $20.000 por venta (se puede subir). <b>«Solo con margen real»</b> además
          aplica la compuerta de valor del build: descarta baratijas (precio del proveedor &lt; $17.000 en la versión
          actual), margen &lt; 20 %, sin sugerido, sin stock, título genérico o sin foto. Desmárcala para ver productos
          baratos que igual dejan buena ganancia.</li>
        <li><b>«sugerido &gt; 5 × costo»</b>: el precio sugerido es más de 5 veces lo que cobra el proveedor; no se
          descarta, pero verifica el precio de mercado antes de venderlo a ese precio (D-395).</li>
        <li><b>Puntaje ★</b> (ej. 5,43): el entero es la seguridad (5 = la más alta), el primer decimal el margen
          (0–5; cada punto duplica la ganancia: $5.000, $10.000 … $80.000) y el segundo las señales de producto
          establecido (variantes, proveedor verificado, ≥ 3 fotos, stock ≥ 100).</li>
        <li><b>Tipos de catálogo</b>: relojes, camisetas, perfumes, bolsos, gorras… son muchos modelos intercambiables
          (como camisetas verdes, rojas y azules). Con «agrupar tipos de catálogo» cada uno de esos tipos ocupa una sola
          tarjeta (su mejor modelo) con cuántos modelos y proveedores tiene; «ver los N» abre todos. Los <b>productos
          héroe</b> (una función distintiva que se vende sola) siguen como tarjetas individuales.</li>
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
    <span className="chip sx-markup" title="Sugerido > 5 × el costo: verifique el precio de mercado antes de venderlo a ese precio">
      <AlertTriangle size={12} />sugerido &gt; 5 × costo
    </span>
  )
}

const pClass = (p) => (p == null ? '' : p >= 0.95 ? 'hi' : p >= 0.8 ? 'mid' : 'lo')

export function ExplorerCard({ w, m, onOpen, onOpenGroup }) {
  const x = w.explorer || {}
  const p = x.p_le?.[String(m)]
  const ci = x.s_ci90
  const failed = x.gate_failed || []
  const signals = Object.entries(x.signals || {}).filter(([, v]) => v).map(([k]) => SIGNAL_LABEL[k] || k)
  return (
    <button className="card v2-card sx-card" onClick={() => onOpen(w.cluster_id)}>
      <div className="thumb">
        <Img src={w.image} alt={w.canonical_title} />
        {x.score_m != null && (
          <div className={`ws ${x.score_m >= 5 ? 'hot' : ''}`} title="Puntaje: seguridad (entero), margen (1.er decimal), señales (2.º decimal)">
            <Star size={11} style={{ verticalAlign: '-1px' }} /> {x.score_m.toLocaleString('es-CO', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
        )}
        {w.is_candidate && <div className="v2-rank" title="También está en la lista del tester (candidato ≤ 2)">tester</div>}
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

        <CatalogStrip g={w.type_competition?.group} onOpenGroup={onOpenGroup} />
        <TypeLine t={w.type_competition} />

        <div className="v2-pbar" title={`Probabilidad de que lo vendan como máximo ${m} proveedores`}>
          <div className="v2-pbar-head">
            <ShieldCheck size={13} /><span>Seguridad ≤ {m}</span>
            <b className={pClass(p)}>{p == null ? '—' : pct(p)}</b>
          </div>
          <div className="v2-pbar-track"><span className={pClass(p)} style={{ width: `${(p || 0) * 100}%` }} /></div>
        </div>

        <div className="sx-money">
          <div><span className="v2-muted">Costo</span><b>{money(x.sale_price)}</b></div>
          <div><span className="v2-muted">Sugerido</span><b>{money(x.suggested_price)}</b></div>
          <div className="sx-gain"><span className="v2-muted">Ganas</span><b>{money(x.margin_abs)}</b>
            {x.margin_rel != null && <span className="v2-muted"> ({pct(x.margin_rel)})</span>}</div>
        </div>

        <div className="chips">
          {x.stock != null && <span className="chip" title="Unidades en stock (bodegas y variaciones)"><Package size={12} />{fmtN(x.stock)} u.</span>}
          {signals.length > 0 && <span className="chip" title={signals.join(' · ')}>{signals.length}/4 señales</span>}
          {x.demand_users > 0 && (
            <span className="chip sx-demand" title={`Dropshippers con el producto en un inventario propio; ${fmtN(x.demand_units)} unidades ya salieron. Indicio, no ventas; también es competencia.`}>
              <TrendingUp size={12} />{plural(x.demand_users, 'dropshipper', 'dropshippers')}
            </span>
          )}
          {w.markup_warning && <MarkupWarning />}
          {failed.length > 0 && (
            <span className="chip v2-muted" title="Reglas de la compuerta de valor que no pasa">
              descartado: {failed.map((f) => GATE_LABEL[f] || f).join(', ')}
            </span>
          )}
        </div>
        <div className="v2-card-foot">
          <span>{dominioLabel(w.dominio_uso) || 'sin categoría'}</span>
          <span className="v2-muted">· {plural(w.n_listings, 'listado', 'listados')}</span>
        </div>
      </div>
    </button>
  )
}
