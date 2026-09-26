// "Revisión de pares": fast side-by-side labeling. Labels are PairLabel rows (source HUMAN) that seed the evaluation set.
import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowRight, Keyboard, RefreshCw, Gavel } from 'lucide-react'
import { fetchReviewPairs, fetchReviewStats, postPairLabel } from '../../api.js'
import { CandidateBadge, Img, LABELS, LABEL_SHORT, fmtN, money, num } from './shared.jsx'
import { canAct, createLatest, refillOutcome, skipKeys } from './reviewQueue.js'

const STRATEGIES = [
  ['gray', 'Zona gris', 'Pares entre proveedores con similitud visual 0.80–0.95: donde el modelo más duda.'],
  ['winners', 'Ganadores', 'Pares que tocan ganadores candidatos, del mejor rank hacia abajo: vecinos pendientes fuera del clúster (¿duplicado no encontrado?) y pares dentro (¿la fusión es correcta?). Sin fotos genéricas ni pares que el juez ya resolvió.'],
  ['random', 'Aleatorio', 'Muestra uniforme de pares candidatos entre proveedores: mide la tasa real de acierto.'],
  ['verif', 'Verificación', 'Cabeza de la lista de entregables (por rank_v2): los parecidos pendientes de otro proveedor en cualquier banda y vecinos por título con otra foto. Cada respuesta decide si el candidato sigue siendo de ≤ 2 proveedores. Los vecinos por título (otra foto) salen solo en el lote del script (export_review_pairs.py --queues verif).'],
]
const RELATION = {
  gray_zone: 'Zona gris visual', random: 'Muestra aleatoria', title_core_equal: 'title_core idéntico',
  outside_neighbor: 'Vecino fuera del clúster candidato', intra_cluster: 'Dentro del clúster candidato',
  verif_top: 'Verificación: par pendiente con otro proveedor', verif_text: 'Verificación: vecino por título (otra foto)',
}
const BATCH = 20

const store = {
  get: (k, d) => { try { return window.localStorage.getItem(k) ?? d } catch { return d } },
  set: (k, v) => { try { window.localStorage.setItem(k, v) } catch { /* private mode */ } },
}

function preload(pair) {
  if (!pair) return
  for (const p of [pair.a, pair.b]) {
    for (const u of [p.image, ...(p.gallery || [])]) if (u) { const i = new Image(); i.src = u }
  }
}

function ProductPanel({ p, side, cluster, ctx }) {
  const images = [p.image, ...(p.gallery || [])].filter(Boolean)
  const [main, setMain] = useState(0)
  useEffect(() => setMain(0), [p.id])
  return (
    <div className="v2-panel">
      <div className="v2-panel-img">
        <Img src={images[main]} alt={p.title} />
        <span className="v2-side">{side}</span>
      </div>
      <div className="v2-panel-info">
        <div className="v2-panel-title" title={p.title}>{p.title}</div>
        <div className="v2-panel-price">{money(p.price)}</div>
        {p.suggested_price != null && <div className="v2-muted">sugerido {money(p.suggested_price)}</div>}
        <div className="v2-panel-row"><span>Proveedor</span><b title={`#${p.supplier_id}`}>{p.supplier}</b></div>
        <div className="v2-panel-row"><span>Listado</span><b className="v2-mono">#{p.id}</b></div>
        <div className="v2-panel-row"><span>title_core</span><b className="v2-mono v2-ellipsis" title={p.title_core}>{p.title_core || '—'}</b></div>
        <div className="v2-panel-row"><span>Clúster v2</span>
          <b>{cluster ? `#${cluster}` : '—'}</b></div>
        {/* "candidato" only when this side is the candidate cluster of the pair (H-151) */}
        {cluster && cluster === ctx.winner_cluster_id && ctx.winner_is_candidate && (
          <div className="v2-panel-row"><span>Ganador</span><CandidateBadge rank={ctx.winner_rank} /></div>
        )}
        <div className="v2-gallery">
          {images.map((u, i) => (
            <button key={u} className={i === main ? 'on' : ''} onClick={() => setMain(i)} title={`Imagen ${i + 1}`}>
              <Img src={u} />
            </button>
          ))}
          {images.length <= 1 && <span className="v2-muted">sin más fotos</span>}
        </div>
      </div>
    </div>
  )
}

function Signals({ pair }) {
  const s = pair.signals
  const items = []
  if (s) {
    if (s.visual_cos != null) items.push(['Visual', num(s.visual_cos), s.visual_cos >= 0.95 ? 'hi' : s.visual_cos >= 0.8 ? 'mid' : 'lo'])
    if (s.visual_max_img != null) items.push(['Visual máx', num(s.visual_max_img), ''])
    if (s.title_cos_minilm != null) items.push(['Título', num(s.title_cos_minilm), s.title_cos_minilm >= 0.9 ? 'hi' : ''])
    if (s.title_cos_bge != null) items.push(['Título BGE', num(s.title_cos_bge), ''])
    if (s.phash_min_hamming != null) items.push(['pHash', s.phash_min_hamming, s.phash_min_hamming <= 8 ? 'hi' : ''])
    if (s.price_ratio != null) items.push(['Precio', num(s.price_ratio), s.price_ratio < 0.5 ? 'lo' : ''])
    if (s.title_core_equal) items.push(['title_core', 'igual', 'hi'])
  }
  const ctx = pair.context
  return (
    <div className="v2-signals">
      <span className="v2-relation">{RELATION[ctx.relation] || ctx.relation || pair.origin}</span>
      {ctx.winner_cluster_id && (
        <span className="v2-muted">
          {ctx.winner_is_candidate ? `candidato${ctx.winner_rank != null ? ` #${fmtN(ctx.winner_rank)}` : ''} · ` : ''}clúster #{ctx.winner_cluster_id} · {ctx.winner_cluster_title}
        </span>
      )}
      {ctx.band && <span className="v2-muted">banda {ctx.band}{ctx.judge_priority ? ` · prioridad ${ctx.judge_priority}` : ''}{ctx.fused != null ? ` · fused ${num(ctx.fused)}` : ''}</span>}
      {items.map(([k, v, c]) => <span key={k} className={`v2-sig big ${c}`}><i>{k}</i>{v}</span>)}
      {!s && <span className="v2-muted">sin señales de candidate_pairs</span>}
      {s?.lanes?.length > 0 && <span className="v2-muted">carriles: {s.lanes.join(', ')}</span>}
      {pair.judgments.map((j, i) => (
        <span key={i} className={`v2-verdict v-${j.same_product ? 'SAME' : 'DIFFERENT'}`} title={j.reasoning || ''}>
          <Gavel size={11} /> {j.model}: {j.relation || (j.same_product ? 'SAME' : 'DIFFERENT')} · {num(j.confidence)}
        </span>
      ))}
    </div>
  )
}

export default function PairReview() {
  const [strategy, setStrategy] = useState(() => store.get('mse.review.strategy', 'gray'))
  const [labeledBy, setLabeledBy] = useState(() => store.get('mse.review.labeledBy', 'dueño'))
  const [includeJudged, setIncludeJudged] = useState(false)
  const [queue, setQueue] = useState([])
  const [meta, setMeta] = useState(null)
  const [stats, setStats] = useState(null)
  const [session, setSession] = useState(0)
  const [last, setLast] = useState(null)
  const [notes, setNotes] = useState('')
  const [toast, setToast] = useState(null)
  const [loading, setLoading] = useState(true)
  const [exhausted, setExhausted] = useState(false)
  // the server only returned pairs already seen: the skip list could not name them all (H-195)
  const [stalled, setStalled] = useState(false)
  const [err, setErr] = useState(null)
  const queueRef = useRef([])
  const doneRef = useRef(new Set()) // labeled or skipped this session: never shown again
  const skippedRef = useRef([]) // skipped with →, in order: the server cannot know them (H-195)
  const pendingRef = useRef(new Set()) // labels whose POST has not landed yet
  const statsLatest = useRef(createLatest()) // a slow stats answer must not overwrite a newer one
  const fetching = useRef(false)
  const reqId = useRef(0)
  const inflight = useRef(null) // AbortController of the request in flight (H-150)
  const toastTimer = useRef(null)

  queueRef.current = queue
  const pair = queue[0]
  // The error view replaces the pair view: while it is shown, the shortcuts must not label or
  // skip queue[0], a pair the owner cannot see (review 2, H-187; same class as H-133).
  const errRef = useRef(null)
  errRef.current = err

  const flash = (kind, text) => {
    setToast({ kind, text })
    clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(null), 1300)
  }
  const refreshStats = useCallback(() => {
    const isLatest = statsLatest.current.next()
    fetchReviewStats().then((d) => { if (isLatest()) setStats(d) }).catch(() => {})
  }, [])

  const refill = useCallback(async (reset = false) => {
    if (fetching.current && !reset) return
    const my = ++reqId.current // a reset (strategy change) supersedes any request in flight
    // ...and cancels it: React.StrictMode mounts effects twice in dev, and without this the
    // superseded request kept the server busy and doubled the wait (H-150).
    inflight.current?.abort()
    const ctrl = new AbortController()
    inflight.current = ctrl
    fetching.current = true
    try {
      const base = reset ? [] : queueRef.current
      // labelled pairs are excluded by the server once saved: only skipped, in-flight and queued pairs
      // go in ?skip= (before, the labelled ones filled the 300-key cap and the queue looked empty, H-195)
      const skip = skipKeys({ skipped: skippedRef.current, pending: [...pendingRef.current],
        queued: base.map((p) => p.key) }).keys.join(',')
      const params = { strategy, limit: BATCH, skip, ...(strategy === 'winners' && includeJudged ? { include_judged: 1 } : {}) }
      const d = await fetchReviewPairs(params, { signal: ctrl.signal })
      if (my !== reqId.current) return
      const seen = new Set(base.map((p) => p.key))
      const fresh = d.pairs.filter((p) => !seen.has(p.key) && !doneRef.current.has(p.key))
      setMeta(d); setErr(null)
      setQueue((q) => {
        const cur = reset ? [] : q
        const have = new Set(cur.map((p) => p.key))
        return [...cur, ...fresh.filter((p) => !have.has(p.key))]
      })
      const outcome = refillOutcome(d.pairs.length, fresh.length)
      setExhausted(outcome === 'exhausted')
      setStalled(outcome === 'stalled')
    } catch (e) {
      if (e?.name === 'AbortError') return
      if (my === reqId.current) setErr(String(e))
    } finally {
      if (inflight.current === ctrl) inflight.current = null
      if (my === reqId.current) { fetching.current = false; setLoading(false) }
    }
  }, [strategy, includeJudged])

  useEffect(() => {
    setLoading(true); setQueue([]); setExhausted(false); setStalled(false); refill(true); refreshStats()
    return () => { inflight.current?.abort(); inflight.current = null; fetching.current = false }
  }, [strategy, refill, refreshStats])
  useEffect(() => {
    if (!loading && !exhausted && !stalled && !err && queue.length <= 3) refill()
  }, [queue.length, loading, exhausted, stalled, err, refill])
  useEffect(() => { preload(queue[1]); preload(queue[2]) }, [queue])
  useEffect(() => { store.set('mse.review.strategy', strategy) }, [strategy])
  useEffect(() => { store.set('mse.review.labeledBy', labeledBy) }, [labeledBy])

  const advance = () => { setQueue((q) => q.slice(1)); setNotes('') }

  const label = useCallback((code) => {
    const p = queueRef.current[0]
    if (!canAct({ pair: p, error: errRef.current })) return
    doneRef.current.add(p.key)
    pendingRef.current.add(p.key)
    advance()
    setSession((n) => n + 1)
    setLast({ key: p.key, code })
    flash(code === 'DIFFERENT' ? 'reject' : 'match', `✓ ${LABEL_SHORT[code]} · #${p.pid_a} ↔ #${p.pid_b}`)
    postPairLabel({ pid_a: p.pid_a, pid_b: p.pid_b, label: code, notes: notes || null, labeled_by: labeledBy || null, origin: p.origin })
      .then(() => { pendingRef.current.delete(p.key); refreshStats() })
      .catch((e) => {
        pendingRef.current.delete(p.key)
        doneRef.current.delete(p.key)
        setQueue((q) => [p, ...q])
        setSession((n) => n - 1)
        flash('reject', `No se guardó: ${e.message}`)
      })
  }, [notes, labeledBy, refreshStats])

  const skip = useCallback(() => {
    const p = queueRef.current[0]
    if (!canAct({ pair: p, error: errRef.current })) return
    doneRef.current.add(p.key)
    skippedRef.current.push(p.key)
    advance()
  }, [])

  const reload = () => {
    doneRef.current = new Set(); skippedRef.current = []
    setLoading(true); setExhausted(false); setStalled(false); setErr(null); refill(true)
  }

  // No listener at all while no pair is visible (empty queue, loading, error, skip limit): 1–4 and →
  // must never act on a pair the owner cannot see (H-133, H-187, H-195).
  const actionable = canAct({ pair, error: err })
  useEffect(() => {
    if (!actionable) return undefined
    const onKey = (e) => {
      // Holding a key auto-repeats: without this, one press labelled several pairs unseen (H-133).
      if (e.repeat || errRef.current) return
      const tag = (e.target.tagName || '').toLowerCase()
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.ctrlKey || e.metaKey || e.altKey) return
      const l = LABELS.find((x) => x.key === e.key)
      if (l) { e.preventDefault(); label(l.code) } else if (e.key === 'ArrowRight') { e.preventDefault(); skip() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [label, skip, actionable])

  const s = stats?.by_label || {}
  const desc = STRATEGIES.find(([k]) => k === strategy)?.[2]

  return (
    <div className="page v2-review">
      <div className="page-head">
        <div className="eyebrow">v2 · conjunto de evaluación</div>
        <h1>Revisión de pares</h1>
        <p>¿Son el <b>mismo artículo físico</b>? Cada etiqueta se guarda como <code>PairLabel</code> humano y alimenta el conjunto de evaluación.
          Teclas: <b>1</b> mismo · <b>2</b> variante · <b>3</b> distinto · <b>4</b> no sé · <b>→</b> siguiente sin etiquetar.</p>
      </div>

      <div className="toolbar v2-toolbar">
        <div className="v2-seg" role="tablist" aria-label="Estrategia">
          {STRATEGIES.map(([k, l]) => (
            <button key={k} role="tab" aria-selected={strategy === k} className={strategy === k ? 'on' : ''} onClick={() => setStrategy(k)}>{l}</button>
          ))}
        </div>
        {strategy === 'winners' && (
          <label className="v2-check" title="Incluir pares que el juez ya resolvió con confianza ≥ 0,8">
            <input type="checkbox" checked={includeJudged} onChange={(e) => setIncludeJudged(e.target.checked)} />incluir juzgados</label>
        )}
        <label className="v2-labeler">Etiquetador
          <input value={labeledBy} onChange={(e) => setLabeledBy(e.target.value)} maxLength={128} />
        </label>
        <span className="nav-spacer" />
        <span className="count-pill">Esta sesión: <b>{fmtN(session)}</b></span>
        <span className="count-pill" title="Etiquetas humanas guardadas (todas las sesiones)">
          Total: <b>{fmtN(stats?.human)}</b> · <span className="v2-good">{fmtN(s.SAME ?? 0)} mismo</span> · {fmtN(s.VARIANT ?? 0)} var. · <span className="v2-bad">{fmtN(s.DIFFERENT ?? 0)} dist.</span> · {fmtN(s.UNSURE ?? 0)} ?
        </span>
        <span className="count-pill">En cola: <b>{fmtN(queue.length)}</b></span>
      </div>
      <p className="v2-muted v2-strategy-desc">{desc}
        {meta?.fallback && <b className="v2-warn"> {meta.note || 'Modo alternativo.'}</b>}
        {meta && <> · fuente: <code>{meta.source}</code>{meta.band && <> · banda visual [{num(meta.band[0])}, {num(meta.band[1])})</>}</>}
        {meta?.winners?.excluded_generic_products > 0 && <> · {fmtN(meta.winners.excluded_generic_products)} listados con foto genérica excluidos</>}
      </p>

      {err ? (
        <div className="empty-state">No se pudo cargar la cola. {err} <button className="v2-btn" onClick={() => refill(true)}><RefreshCw size={14} /> Reintentar</button></div>
      ) : loading && !pair ? (
        <div className="loading"><div className="spinner" />Buscando pares…</div>
      ) : !pair && stalled ? (
        <div className="empty-state">
          <div className="big">Se alcanzó el límite de pares omitidos, recarga</div>
          Omitiste muchos pares en esta sesión y el servidor solo devuelve pares que ya viste. Recarga para empezar de
          nuevo (los pares omitidos vuelven a la cola; los etiquetados no).
          <div style={{ marginTop: 14 }}><button className="v2-btn" onClick={reload}><RefreshCw size={14} /> Recargar</button></div>
        </div>
      ) : !pair ? (
        <div className="empty-state">
          <div className="big">No quedan pares en esta estrategia</div>
          {meta?.note || 'Prueba otra estrategia o vuelve cuando haya nuevos candidatos.'}
          <div style={{ marginTop: 14 }}><button className="v2-btn" onClick={reload}><RefreshCw size={14} /> Volver a consultar</button></div>
        </div>
      ) : (
        <>
          <Signals pair={pair} />
          <div className="v2-pair">
            <ProductPanel p={pair.a} side="A" cluster={pair.context.cluster_a} ctx={pair.context} />
            <ProductPanel p={pair.b} side="B" cluster={pair.context.cluster_b} ctx={pair.context} />
          </div>
          <div className="v2-actionbar">
            <div className="v2-actions">
              {LABELS.map((l) => (
                // e.detail > 1: second click of a double click, which would label the NEXT pair unseen (H-195)
                <button key={l.code} className={`v2-lbtn ${l.cls}`} onClick={(e) => { e.currentTarget.blur(); if (e.detail > 1) return; label(l.code) }}>
                  <kbd>{l.key}</kbd>{l.text}
                </button>
              ))}
              <button className="v2-lbtn skip" onClick={(e) => { e.currentTarget.blur(); if (e.detail > 1) return; skip() }}><kbd>→</kbd>Siguiente <ArrowRight size={15} /></button>
            </div>
            <div className="v2-notes">
              <input value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Nota opcional (p. ej. «misma foto, distinto voltaje»)…" maxLength={4000} />
              <span className="v2-muted"><Keyboard size={13} style={{ verticalAlign: '-2px' }} /> los atajos no actúan mientras escribes</span>
              {last && <span className="v2-muted">Último: {LABEL_SHORT[last.code]} · {last.key}</span>}
            </div>
          </div>
        </>
      )}
      {toast && <div className={`toast ${toast.kind}`}>{toast.text}</div>}
    </div>
  )
}
