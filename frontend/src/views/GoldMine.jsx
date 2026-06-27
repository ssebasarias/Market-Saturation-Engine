import { useEffect, useState } from 'react'
import { Users, TrendingUp, Layers } from 'lucide-react'
import { fetchGoldMine } from '../api.js'

const money = (n) => (n == null ? '—' : '$' + Number(n).toLocaleString('es-CO'))
const satLabel = { LOW: 'Low sat', LOW_DATA: 'Low sat', MID: 'Medium', HIGH: 'High', SATURATED: 'Saturated' }

export default function GoldMine() {
  const [items, setItems] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => { fetchGoldMine(1).then(setItems).catch((e) => setErr(String(e))) }, [])

  if (err) return <div className="page"><div className="empty-state">Backend not reachable. {err}</div></div>
  if (!items) return <div className="page"><div className="loading"><div className="spinner" />Loading opportunities…</div></div>

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Ranked opportunities</div>
        <h1>The Gold Mine</h1>
        <p>Product concepts ranked by <b>winner score</b> — a blend of low market saturation and healthy margin.
          Each card is one resolved concept (its near-duplicate listings collapsed across suppliers).</p>
      </div>

      <div className="toolbar">
        <span className="count-pill"><b>{items.length}</b> candidates on this page</span>
        <span className="count-pill">sorted by <b>winner score</b></span>
      </div>

      <div className="grid">
        {items.map((it) => {
          const ws = Math.round((it.winner_score || 0) * 100)
          const sat = (it.saturation || 'LOW_DATA').toUpperCase()
          return (
            <div className="card" key={it.cluster_id || it.id}>
              <div className="thumb">
                {it.image
                  ? <img src={it.image} alt={it.title} loading="lazy" onError={(e) => { e.target.style.opacity = 0.15 }} />
                  : null}
                <div className={`ws ${ws >= 70 ? 'hot' : ''}`}>★ {(it.winner_score || 0).toFixed(2)}</div>
              </div>
              <div className="body">
                <div className="title">{it.title || 'Untitled concept'}</div>
                <div className="meta">
                  <span className="price">{money(it.price)}</span>
                  <span className="supplier">{it.supplier || ''}</span>
                </div>
                <div className="chips">
                  <span className="chip"><Users size={12} />{it.competitors} {it.competitors === 1 ? 'seller' : 'sellers'}</span>
                  {it.profit_margin != null && <span className="chip margin"><TrendingUp size={12} />{it.profit_margin}% margin</span>}
                  <span className={`chip sat-${sat}`}><Layers size={12} />{satLabel[sat] || sat}</span>
                </div>
                <div className="scorebar"><span style={{ width: `${ws}%` }} /></div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
