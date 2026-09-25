import { useEffect, useState } from 'react'
import { fetchOverview } from '../api.js'
import ResumenV2 from './v2/ResumenV2.jsx'

// es-CO like the "Resumen v2" row on the same screen (H-154).
const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('es-CO'))

export default function Overview() {
  const [s, setS] = useState(null)
  const [err, setErr] = useState(null)
  useEffect(() => { fetchOverview().then(setS).catch((e) => setErr(String(e))) }, [])

  if (err) return <div className="page"><div className="empty-state">Backend not reachable. {err}</div></div>
  if (!s) return <div className="page"><div className="loading"><div className="spinner" />Loading live metrics…</div></div>

  const d = s.decider || {}
  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Pipeline status · live database</div>
        <h1>Saturation-aware product discovery</h1>
        <p>
          A staged pipeline ingests a marketplace catalog, resolves near-duplicate listings into product
          <em> concepts</em> with a LightGBM duplicate model, measures how saturated each concept is across
          suppliers, and ranks the openings. Every number below is computed live from the database.
        </p>
      </div>

      <ResumenV2 />

      <div className="kpi-grid">
        <div className="kpi"><div className="label">Products ingested</div><div className="value">{fmt(s.products)}</div><div className="sub">with visual + text embeddings</div></div>
        <div className="kpi accent"><div className="label">Product concepts</div><div className="value">{fmt(s.clusters)}</div><div className="sub">{fmt(s.multi_member_clusters)} multi-supplier</div></div>
        <div className="kpi"><div className="label">Pairwise decisions</div><div className="value">{fmt(s.pairwise_decisions)}</div><div className="sub">by the Decider model</div></div>
        <div className="kpi violet"><div className="label">Winner candidates</div><div className="value">{fmt(s.candidates)}</div><div className="sub">low-saturation openings</div></div>
      </div>

      <div className="panel">
        <h3>The Decider — LightGBM duplicate model</h3>
        <p className="muted">
          Trained on weak-labelled product pairs (title / SKU matches across suppliers) and evaluated honestly.
          Top features: visual-centroid cosine, physical-dimension ratios, weight &amp; price ratios.
        </p>
        <div className="kpi-grid" style={{ marginTop: 16, marginBottom: 0 }}>
          <div className="kpi accent"><div className="label">F1 macro</div><div className="value">{d.f1_macro != null ? d.f1_macro.toLocaleString('es-CO', { minimumFractionDigits: 3, maximumFractionDigits: 3 }) : '—'}</div><div className="sub">honest eval</div></div>
          <div className="kpi"><div className="label">Train pairs</div><div className="value">{fmt(d.n_train)}</div><div className="sub">weak supervision</div></div>
          <div className="kpi"><div className="label">Pairs to audit</div><div className="value">{fmt(s.needs_audit)}</div><div className="sub">gray zone → Match Lab</div></div>
        </div>
      </div>

      <div className="panel">
        <h3>Pipeline</h3>
        <p className="muted">Each stage is an independent worker; ingestion is pluggable (this demo runs on a real scraped catalog).</p>
        <div className="flow">
          <span className="step">Ingestion</span><span className="arr">→</span>
          <span className="step">Loader · saturation filter</span><span className="arr">→</span>
          <span className="step">Vectorizer · SigLIP + MiniLM</span><span className="arr">→</span>
          <span className="step">Clusterizer · Decider</span><span className="arr">→</span>
          <span className="step">Scorers · winner / opportunity</span><span className="arr">→</span>
          <span className="step">Gold Mine</span>
        </div>
      </div>
    </div>
  )
}
