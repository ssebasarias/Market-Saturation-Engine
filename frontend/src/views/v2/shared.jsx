// Shared formatters, labels and small components for the v2 pages (Spanish UI).
import { useEffect, useState } from 'react'
import { ShieldCheck, ShieldAlert, ShieldQuestion, Clock, ImageOff, Trophy } from 'lucide-react'

// Every number goes through es-CO (thousands "21.464", decimals "0,92") — H-154.
const fixed = (d) => ({ minimumFractionDigits: d, maximumFractionDigits: d })
export const money = (n) => (n == null ? '—' : '$' + Math.round(Number(n)).toLocaleString('es-CO'))
export const fmtN = (n) => (n == null ? '—' : Number(n).toLocaleString('es-CO'))
export const pct = (n, d = 0) => (n == null ? '—' : (Number(n) * 100).toLocaleString('es-CO', fixed(d)) + ' %')
// A value that is already a percentage (e.g. coverage_pct = 0.31 → "0,31 %").
export const pctRaw = (n, d = 2) => (n == null ? '—' : Number(n).toLocaleString('es-CO', { maximumFractionDigits: d }) + ' %')
export const num = (n, d = 2) => (n == null ? '—' : Number(n).toLocaleString('es-CO', fixed(d)))
// "1 listado" / "3 listados" with the count formatted.
export const plural = (n, one, many) => `${fmtN(n)} ${Number(n) === 1 ? one : many}`

export const priceRange = (min, max) => {
  if (min == null && max == null) return '—'
  if (min == null || max == null || Number(min) === Number(max)) return money(min ?? max)
  return `${money(min)} – ${money(max)}`
}

// margin_est is a fraction (0.35 = 35 %) per docs/ui-v2.md; tolerate percentages.
export const marginPct = (m) => {
  if (m == null) return '—'
  const v = Math.abs(m) <= 5 ? m * 100 : m
  return `${Math.round(v)} %`
}

export const TIER_LABEL = {
  NONE: 'Sin oferta', UNIQUE: 'Único', LOW: 'Baja', MEDIUM: 'Media', HIGH: 'Alta', SATURATED: 'Saturado',
}
export const TIER_HINT = {
  NONE: '0 proveedores', UNIQUE: '1 proveedor', LOW: '2 proveedores', MEDIUM: '3–5 proveedores',
  HIGH: '6–10 proveedores', SATURATED: 'más de 10 proveedores',
}
export const TIERS = ['UNIQUE', 'LOW', 'MEDIUM', 'HIGH', 'SATURATED']

export const STATUS_LABEL = {
  VERIFIED: 'verificado', UNVERIFIED: 'sin verificar', PENDING: 'pendiente', REJECTED: 'rechazado',
}
export const STATUSES = ['VERIFIED', 'UNVERIFIED', 'PENDING', 'REJECTED']

// How the doubtful (gray) pairs of a cluster were resolved: API field verification_basis (D-149 (1)).
// A cluster VERIFIED by the calibrated scorer alone (ps1 rejected its gray pairs) is not the same as one
// the judge looked at: the badge says which.
export const BASIS_LABEL = { judge: 'juez', scorer: 'scorer', claude: 'Claude', mixed: 'varias fuentes', none: 'sin pares dudosos' }
export const BASIS_HINT = {
  judge: 'El juez (o una etiqueta humana) resolvió sus pares dudosos',
  scorer: 'Solo el scorer calibrado resolvió sus pares dudosos; ningún veredicto del juez ni etiqueta',
  claude: 'El anotador Claude miró fotos y títulos de sus parecidos de otros proveedores (cola verif) y los decidió',
  mixed: 'Pares dudosos resueltos por más de una fuente (juez, scorer, etiquetas de Claude)',
  none: 'No tenía pares dudosos: las reglas rechazaron todos sus parecidos',
}
export const BASES = ['judge', 'scorer', 'claude', 'mixed', 'none']

export const JOIN_LABEL = {
  AUTO_ACCEPT: 'auto (score alto)', JUDGE_TEXT: 'juez texto', JUDGE_VISION: 'juez visión',
  TITLE_EXACT: 'título exacto', PHASH: 'misma foto', HUMAN: 'humano', SINGLETON: 'único',
  PROPAGATED: 'propagado',
}

// dominio_uso codes of the concept-v2 taxonomy (feat/concept-v2).
export const DOMINIO_LABEL = {
  salud_bienestar: 'Salud y bienestar', belleza_cuidado_personal: 'Belleza y cuidado personal',
  hogar_cocina: 'Hogar y cocina', decoracion: 'Decoración', iluminacion: 'Iluminación',
  limpieza_organizacion: 'Limpieza y organización', herramientas_ferreteria: 'Herramientas y ferretería',
  electronica_accesorios: 'Electrónica y gadgets', audio_video: 'Audio y video',
  celulares_accesorios: 'Celulares y accesorios', computacion_oficina: 'Computación y oficina',
  juguetes_juegos: 'Juguetes y juegos', bebes_maternidad: 'Bebés y maternidad', mascotas: 'Mascotas',
  deportes_fitness: 'Deportes y fitness', ropa_calzado: 'Ropa y calzado',
  bolsos_accesorios_moda: 'Bolsos y accesorios', joyeria_relojes: 'Joyería y relojes',
  automotriz_motos: 'Automotriz y motos', jardin_exterior: 'Jardín y exterior',
  papeleria_arte: 'Papelería y arte', fiestas_eventos: 'Fiestas y eventos',
  bienestar_sexual: 'Bienestar sexual', alimentos_suplementos: 'Alimentos y suplementos',
  no_producto: 'No es producto', no_clasificado: 'Sin clasificar',
}
export const dominioLabel = (d) => (d ? DOMINIO_LABEL[d] || d : null)

// Rules of the ranking-v2 value gate (saturation_engine/services/winners_v2/ranking.py REASON_*), in plain
// Spanish for a dropshipper — shared by the tester's default list and the saturation explorer so the same
// code never shows up raw as "excluido: precio_bajo" in one view and translated in the other (H-511).
export const GATE_LABEL = {
  precio_bajo: 'precio bajo (baratija)', margen_bajo: 'margen bajo', margen_absoluto_bajo: 'ganancia baja',
  margen_desconocido: 'sin precio sugerido', sin_stock: 'sin stock', titulo_generico: 'título genérico',
  sin_foto: 'sin foto válida', listing_kind: 'no es producto',
  // ranking-v4 (D-472 (a)): reglas de costo, sin el precio sugerido
  costo_desconocido: 'sin costo', costo_alto: 'costo alto para contraentrega', baratija: 'baratija (no cubre un pedido contraentrega)',
  caro_para_su_tipo: 'caro frente a parecidos',
}
export const gateLabel = (codes) => (codes || []).map((c) => GATE_LABEL[c] || c).join(', ')

export const LABELS = [
  { code: 'SAME', key: '1', text: 'Mismo producto', short: 'Mismo', cls: 'same' },
  { code: 'VARIANT', key: '2', text: 'Variante', short: 'Variante', cls: 'variant' },
  { code: 'DIFFERENT', key: '3', text: 'Distinto', short: 'Distinto', cls: 'different' },
  { code: 'UNSURE', key: '4', text: 'No sé', short: 'No sé', cls: 'unsure' },
]
export const LABEL_SHORT = Object.fromEntries(LABELS.map((l) => [l.code, l.short]))

export function TierBadge({ tier }) {
  if (!tier) return null
  return <span className={`v2-badge tier-${tier}`} title={TIER_HINT[tier]}>{TIER_LABEL[tier] || tier}</span>
}

// Multi-select "checkbox popover" built on <details>/<summary> (no outside-click JS needed: the
// browser opens/closes it natively). Used for the category filter (D-472 (b), "elegir varias").
// `options`: [{value, label, count?}]. `value`: array of selected `value`s. `onChange`: (array) => void.
export function MultiSelect({ options, value, onChange, placeholder, emptyLabel = 'No hay opciones', ariaLabel }) {
  const selected = new Set(value || [])
  const toggle = (v) => {
    const next = new Set(selected)
    next.has(v) ? next.delete(v) : next.add(v)
    onChange([...next])
  }
  const summary = selected.size === 0 ? placeholder
    : selected.size === 1 ? (options.find((o) => o.value === [...selected][0])?.label || placeholder)
    : `${placeholder} (${selected.size})`
  return (
    <details className="v2-msel" aria-label={ariaLabel}>
      <summary>{summary}</summary>
      <div className="v2-msel-panel">
        {selected.size > 0 && (
          <button type="button" className="v2-msel-clear" onClick={() => onChange([])}>Limpiar</button>
        )}
        {options.length === 0
          ? <div className="v2-muted" style={{ padding: '6px 10px' }}>{emptyLabel}</div>
          : options.map((o) => (
            <label key={o.value} className="v2-msel-opt">
              <input type="checkbox" checked={selected.has(o.value)} onChange={() => toggle(o.value)} />
              <span>{o.label}</span>
              {o.count != null && <span className="v2-muted">{fmtN(o.count)}</span>}
            </label>
          ))}
      </div>
    </details>
  )
}

const STATUS_ICON = { VERIFIED: ShieldCheck, REJECTED: ShieldAlert, PENDING: Clock, UNVERIFIED: ShieldQuestion }

export function StatusBadge({ status, basis }) {
  if (!status) return null
  const Icon = STATUS_ICON[status] || ShieldQuestion
  const withBasis = status === 'VERIFIED' && BASIS_LABEL[basis]
  return (
    <span className={`v2-badge st-${status}${withBasis ? ` basis-${basis}` : ''}`} title={withBasis ? BASIS_HINT[basis] : undefined}>
      <Icon size={11} />{STATUS_LABEL[status] || status}{withBasis && ` (${BASIS_LABEL[basis]})`}
    </span>
  )
}

// A *winner* is a candidate (is_candidate); every other scored cluster only has a tier (H-151).
export function CandidateBadge({ rank }) {
  return (
    <span className="v2-badge cand" title="Ganador candidato: seleccionado por la FDR bayesiana (P(S≤2) alta)">
      <Trophy size={11} />candidato{rank != null && ` #${fmtN(rank)}`}
    </span>
  )
}

// Vigencia del censo vig-v1 (H-544, agente-vigencia): "2 jun" — el día y el mes (sin año) de last_seen_max, en
// español y sin el punto que deja Intl tras el mes abreviado ("2 jun." -> "2 jun").
export function notSeenSince(iso) {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  return d.toLocaleDateString('es-CO', { day: 'numeric', month: 'short' }).replace(/\.$/, '')
}

// Etiqueta discreta: el producto no aparece en ningún paso reciente del censo `deep` del scraper de Dropi desde
// last_seen_max — puede que ya no esté publicado (H-544: en una muestra por ID, ≈ 60 % de estos ya no existía).
// Solo se pinta cuando vigencia = "sin_ver_censo" (build sin medir, o "vista": nada que avisar).
export function VigenciaBadge({ w }) {
  if (!w || w.vigencia !== 'sin_ver_censo') return null
  const since = notSeenSince(w.last_seen_max)
  return (
    <span className="chip v2-muted v2-vigencia" title="Ningún paso reciente del censo del catálogo de Dropi vio este producto: puede que ya no esté publicado. En una muestra por ID, ≈ 60 % de los que llevaban así ya no existía en Dropi (H-544)">
      <Clock size={12} />Sin ver en Dropi{since ? ` desde ${since}` : ''}
    </span>
  )
}

// Verification status only means something for a candidate or a cluster with ≤ 2 suppliers;
// a cluster with 3+ suppliers is simply not eligible, so it shows its tier alone (H-151).
export const showStatus = (winner, nSuppliers) => !!winner && (winner.is_candidate || (nSuppliers ?? 0) <= 2)

export function Img({ src, alt = '', className = '', onClick }) {
  const [broken, setBroken] = useState(false)
  useEffect(() => setBroken(false), [src])
  if (!src || broken) {
    return <div className={`v2-noimg ${className}`} onClick={onClick}><ImageOff size={18} /></div>
  }
  return <img className={className} src={src} alt={alt} loading="lazy" onClick={onClick} onError={() => setBroken(true)} />
}

// P(S≤2) as a bar; colour follows the probability.
export function PBar({ p, upper }) {
  const v = p == null ? null : Math.max(0, Math.min(1, Number(p)))
  const cls = v == null ? '' : v >= 0.7 ? 'hi' : v >= 0.4 ? 'mid' : 'lo'
  return (
    <div className="v2-pbar" title="Probabilidad de que el número real de proveedores sea ≤ 2">
      <div className="v2-pbar-head">
        <span>P(S≤2)</span>
        <b className={cls}>{v == null ? '—' : `${Math.round(v * 100)} %`}</b>
        {upper != null && <span className="v2-muted">S₉₀ ≤ {num(upper, 1)}</span>}
      </div>
      <div className="v2-pbar-track"><span className={cls} style={{ width: `${(v || 0) * 100}%` }} /></div>
    </div>
  )
}

export function useDebounced(value, ms = 300) {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export function DemoBanner({ build, isDemo }) {
  if (!isDemo) return null
  return (
    <div className="v2-demo">
      Datos de demostración (<code>build_version = {build}</code>): productos reales agrupados por <code>title_core</code> exacto;
      P(S≤2) y la bitácora son ilustrativos. La API muestra automáticamente el build real del clusterizador v2 cuando exista.
    </div>
  )
}

// D-530: con muchas páginas (la vista «todos» sin límite, ~48/página) un input "ir a la página N" además de
// anterior/siguiente — antes solo había esas dos, incómodo para saltar lejos en una lista de varias páginas.
export function Pager({ data, page, setPage }) {
  const [jump, setJump] = useState('')
  if (!data || data.num_pages <= 1) return null
  const doJump = (e) => {
    e.preventDefault()
    const n = Math.trunc(Number(jump))
    if (n >= 1 && n <= data.num_pages) setPage(n)
    setJump('')
  }
  return (
    <div className="v2-pager">
      <button className="v2-btn" disabled={!data.previous} onClick={() => setPage(page - 1)}>← Anterior</button>
      <span>Página <b>{data.page}</b> de <b>{data.num_pages}</b></span>
      <button className="v2-btn" disabled={!data.next} onClick={() => setPage(page + 1)}>Siguiente →</button>
      {data.num_pages > 5 && (
        <form className="v2-pager-jump" onSubmit={doJump}>
          <label>
            ir a
            <input type="number" min="1" max={data.num_pages} inputMode="numeric" value={jump}
              onChange={(e) => setJump(e.target.value)} placeholder={String(data.page)} aria-label="Ir a la página" />
          </label>
          <button type="submit" className="v2-btn" disabled={!jump}>ir</button>
        </form>
      )}
    </div>
  )
}
