// Shared formatters, labels and small components for the v2 pages (Spanish UI).
import { useEffect, useState } from 'react'
import { ShieldCheck, ShieldAlert, ShieldQuestion, Clock, ImageOff } from 'lucide-react'

export const money = (n) => (n == null ? '—' : '$' + Math.round(Number(n)).toLocaleString('es-CO'))
export const fmtN = (n) => (n == null ? '—' : Number(n).toLocaleString('es-CO'))
export const pct = (n, d = 0) => (n == null ? '—' : (Number(n) * 100).toFixed(d) + ' %')
export const num = (n, d = 2) => (n == null ? '—' : Number(n).toFixed(d))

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

const STATUS_ICON = { VERIFIED: ShieldCheck, REJECTED: ShieldAlert, PENDING: Clock, UNVERIFIED: ShieldQuestion }

export function StatusBadge({ status }) {
  if (!status) return null
  const Icon = STATUS_ICON[status] || ShieldQuestion
  return (
    <span className={`v2-badge st-${status}`}>
      <Icon size={11} />{STATUS_LABEL[status] || status}
    </span>
  )
}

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

export function Pager({ data, page, setPage }) {
  if (!data || data.num_pages <= 1) return null
  return (
    <div className="v2-pager">
      <button className="v2-btn" disabled={!data.previous} onClick={() => setPage(page - 1)}>← Anterior</button>
      <span>Página <b>{data.page}</b> de <b>{data.num_pages}</b></span>
      <button className="v2-btn" disabled={!data.next} onClick={() => setPage(page + 1)}>Siguiente →</button>
    </div>
  )
}
