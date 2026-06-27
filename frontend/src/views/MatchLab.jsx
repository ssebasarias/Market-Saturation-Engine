import { useEffect, useState, useCallback } from 'react'
import { Check, X, HelpCircle } from 'lucide-react'
import { fetchNextPair, submitDecision } from '../api.js'

const money = (n) => (n == null ? '—' : '$' + Number(n).toLocaleString('es-CO'))
const pct = (n) => (n == null ? '—' : (Number(n) * 100).toFixed(0) + '%')

function ProductCard({ p, side }) {
  if (!p) return null
  return (
    <div className="pcard">
      <div className="pimg">{p.image ? <img src={p.image} alt={p.title} onError={(e) => { e.target.style.opacity = 0.15 }} /> : null}</div>
      <div className="pinfo">
        <div className="ptitle">{p.title || 'Untitled'}</div>
        <div className="prow"><span>{side}</span><b>{money(p.price)}</b></div>
        <div className="prow"><span>Supplier</span><b>{p.supplier || '—'}</b></div>
        <div className="prow"><span>ID</span><b>#{p.id}</b></div>
      </div>
    </div>
  )
}

export default function MatchLab() {
  const [pair, setPair] = useState(null)
  const [loading, setLoading] = useState(true)
  const [reviewed, setReviewed] = useState(0)
  const [toast, setToast] = useState(null)
  const [err, setErr] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    try { setPair(await fetchNextPair()) } catch (e) { setErr(String(e)) } finally { setLoading(false) }
  }, [])

  useEffect(() => { load() }, [load])

  const decide = async (match_decision, kind) => {
    if (!pair?.product) return
    setToast({ kind, text: match_decision === 'MATCH' ? 'Marked as same product' : match_decision === 'NO_MATCH' ? 'Marked as different' : 'Marked ambiguous' })
    setTimeout(() => setToast(null), 1400)
    try {
      const res = await submitDecision({
        product_id: pair.product.id,
        candidate_id: pair.candidate?.id,
        decision: match_decision === 'NO_MATCH' ? 'INCORRECT' : 'CORRECT',
        match_decision,
        source: pair.source,
        context: pair.context,
      })
      setReviewed((n) => n + 1)
      if (res && res.next && res.next.product) setPair(res.next)
      else load()
    } catch (e) { load() }
  }

  if (err) return <div className="page"><div className="empty-state">Backend not reachable. {err}</div></div>

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Human-in-the-loop · gray zone</div>
        <h1>Match Lab</h1>
        <p>When the Decider isn’t confident a pair is the <b>same physical product</b>, it lands here for a human call.
          Each decision becomes ground-truth feedback that sharpens the model. {reviewed > 0 && <b>· {reviewed} reviewed this session</b>}</p>
      </div>

      {loading ? (
        <div className="loading"><div className="spinner" />Finding the next gray-zone pair…</div>
      ) : pair?.empty || !pair?.product ? (
        <div className="empty-state"><div className="big">Queue clear 🎉</div>No pending pairs to audit right now.</div>
      ) : (
        <div className="lab-wrap">
          <div className="lab-context">
            <div className="score-pill"><div className="k">Visual sim</div><div className="v">{pct(pair.context?.visual_score)}</div></div>
            <div className="score-pill"><div className="k">Text sim</div><div className="v">{pct(pair.context?.text_score)}</div></div>
            <div className="score-pill"><div className="k">Decider</div><div className="v gray">{pct(pair.context?.final_score)}</div></div>
          </div>

          <div className="versus">
            <ProductCard p={pair.product} side="Listing A" />
            <div className="vs"><span>VS</span></div>
            <ProductCard p={pair.candidate} side="Listing B" />
          </div>

          <div className="lab-actions">
            <button className="btn no" onClick={() => decide('NO_MATCH', 'reject')}><X size={18} />Different</button>
            <button className="btn maybe" onClick={() => decide('UNSURE', 'match')}><HelpCircle size={18} />Ambiguous</button>
            <button className="btn yes" onClick={() => decide('MATCH', 'match')}><Check size={18} />Same product</button>
          </div>
        </div>
      )}

      {toast && <div className={`toast ${toast.kind}`}>{toast.text}</div>}
    </div>
  )
}
