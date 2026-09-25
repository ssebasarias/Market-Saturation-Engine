// "Resumen v2" tile row for the Overview page (reads /api/v2/overview/).
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { fetchOverviewV2 } from '../../api.js'
import { TIERS, TIER_LABEL, fmtN } from './shared.jsx'

export default function ResumenV2() {
  const [o, setO] = useState(null)
  const [err, setErr] = useState(false)
  useEffect(() => { fetchOverviewV2().then(setO).catch(() => setErr(true)) }, [])

  if (err) return <div className="panel v2-muted">Resumen v2 no disponible (la API <code>/api/v2/</code> no respondió).</div>
  if (!o) return null

  const st = o.winners.by_status
  const tiers = TIERS.map((t) => [t, o.tiers[t] || 0])
  const totalTier = tiers.reduce((a, [, n]) => a + n, 0) || 1
  const conc = o.concepts

  return (
    <div className="panel v2-resumen">
      <div className="v2-resumen-head">
        <h3>Resumen v2</h3>
        <span className="count-pill">build <b>{o.build_version || '—'}</b>{o.is_demo && ' · demostración'}</span>
        <span className="nav-spacer" />
        <Link className="v2-link" to="/v2/ganadores">Ganadores v2 →</Link>
        <Link className="v2-link" to="/v2/familias">Familias →</Link>
        <Link className="v2-link" to="/v2/revision">Revisión de pares →</Link>
      </div>
      <div className="kpi-grid v2-kpis">
        <div className="kpi"><div className="label">Listados vendibles</div><div className="value">{fmtN(o.products.sellable)}</div>
          <div className="sub">de {fmtN(o.products.total)} · {fmtN(o.suppliers.with_sellable)} proveedores</div></div>
        <div className="kpi accent"><div className="label">Clústeres producto</div><div className="value">{fmtN(o.clusters.PRODUCT)}</div>
          <div className="sub">{fmtN(o.clusters.FAMILY)} familias</div></div>
        <div className="kpi violet"><div className="label">Ganadores v2</div><div className="value">{fmtN(o.winners.total)}</div>
          <div className="sub">{st.VERIFIED} verificados · {st.PENDING} pendientes · {st.UNVERIFIED} sin verificar · {st.REJECTED} rechazados</div></div>
        <div className="kpi"><div className="label">Cobertura de concepto</div>
          <div className="value">{conc.available ? `${conc.coverage_pct} %` : '—'}</div>
          <div className="sub">{conc.available ? `${fmtN(conc.products_with_card)} fichas · ${fmtN(conc.n_concepts)} conceptos` : 'tabla product_concepts ausente'}</div></div>
        <div className="kpi"><div className="label">Pares candidatos</div>
          <div className="value">{o.candidate_pairs.available ? fmtN(o.candidate_pairs.count) : '—'}</div>
          <div className="sub">{o.pair_judgments.available ? `${fmtN(o.pair_judgments.count)} juicios del juez` : 'sin juez'} · {fmtN(o.labels.human)} etiquetas humanas</div></div>
      </div>
      <div className="v2-tierbar" title="Distribución de competencia (clústeres PRODUCT)">
        {tiers.map(([t, n]) => n > 0 && (
          <span key={t} className={`tier-${t}`} style={{ flex: n / totalTier }}>{TIER_LABEL[t]} · {n}</span>
        ))}
        {o.clusters.PRODUCT === 0 && <span className="v2-muted">Aún no hay clústeres v2.</span>}
      </div>
    </div>
  )
}
