// Right-side drawer with a v2 cluster: stats, members, children, evidence, verification log.
import { useEffect, useState } from 'react'
import { X, Users, Gavel, Link2, ListTree, ChevronRight } from 'lucide-react'
import { fetchClusterV2 } from '../../api.js'
import {
  BASIS_LABEL, CandidateBadge, Img, PBar, STATUS_LABEL, StatusBadge, TierBadge, JOIN_LABEL, LABEL_SHORT, dominioLabel, fmtN,
  marginPct, money, num, pct, plural, priceRange, showStatus,
} from './shared.jsx'
import { decisionText, resemblance } from './outsideCandidate.js'
import { MarketLine, TrendsLine, TypeLine } from './SaturationExplorer.jsx'

const Stat = ({ k, v, sub }) => (
  <div className="v2-stat"><div className="k">{k}</div><div className="v">{v}</div>{sub && <div className="s">{sub}</div>}</div>
)

function SignalChips({ s }) {
  if (!s) return <span className="v2-muted">sin señales</span>
  const chips = []
  if (s.visual_cos != null) chips.push(['visual', num(s.visual_cos)])
  if (s.visual_max_img != null) chips.push(['visual máx', num(s.visual_max_img)])
  if (s.title_cos_minilm != null) chips.push(['título', num(s.title_cos_minilm)])
  if (s.title_cos_bge != null) chips.push(['título bge', num(s.title_cos_bge)])
  if (s.phash_min_hamming != null) chips.push(['pHash', s.phash_min_hamming])
  if (s.price_ratio != null) chips.push(['precio', num(s.price_ratio)])
  if (s.title_core_equal) chips.push(['title_core', '='])
  return <span className="v2-sigs">{chips.map(([k, v]) => <span key={k} className="v2-sig"><i>{k}</i>{v}</span>)}</span>
}

function LogEntry({ e }) {
  const verdict = e.verdict ? <span className={`v2-verdict v-${e.verdict}`}>{e.verdict}</span> : null
  return (
    <li>
      <span className="v2-log-step">{e.step || 'evento'}</span>
      {verdict}
      <span className="v2-log-text">
        {e.detail || ''}
        {e.pid_a && <> #{e.pid_a} ↔ #{e.pid_b}</>}
        {e.model && <> · {e.model}</>}
        {e.confidence != null && <> · conf {num(e.confidence)}</>}
        {e.n_suppliers_verified != null && <> · proveedores verificados: <b>{e.n_suppliers_verified}</b></>}
      </span>
      {e.at && <span className="v2-muted v2-log-at">{new Date(e.at).toLocaleString('es-CO')}</span>}
    </li>
  )
}

export default function ClusterDrawer({ clusterId, onClose }) {
  const [id, setId] = useState(clusterId)
  const [d, setD] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => setId(clusterId), [clusterId])
  useEffect(() => {
    if (!id) return undefined
    setD(null); setErr(null)
    // opening B while A still loads: A's answer must not appear under B (H-195)
    const ctrl = new AbortController()
    fetchClusterV2(id, { signal: ctrl.signal })
      .then((x) => { if (!ctrl.signal.aborted) setD(x) })
      .catch((e) => { if (!ctrl.signal.aborted && e?.name !== 'AbortError') setErr(String(e)) })
    return () => ctrl.abort()
  }, [id])
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  if (!clusterId) return null
  const w = d?.winner_detail
  const ev = d?.evidence
  // Suppliers card: the stored verification status of the winner row (H-154), not the clusterizer's
  // n_suppliers_verified, which is NULL in almost every cluster.
  const verifiedSub = !d ? null : w
    ? `${STATUS_LABEL[w.verification_status] || w.verification_status}${
      w.verification_status === 'VERIFIED' && BASIS_LABEL[w.verification_basis] ? ` (${BASIS_LABEL[w.verification_basis]})` : ''}${
      d.n_suppliers_verified != null && d.n_suppliers_verified !== d.n_suppliers ? ` · ${fmtN(d.n_suppliers_verified)} tras verificar` : ''}`
    : d.n_suppliers_verified != null ? `${fmtN(d.n_suppliers_verified)} verificados` : null

  return (
    <div className="v2-overlay" onClick={onClose}>
      <aside className="v2-drawer" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Detalle del clúster">
        <button className="v2-close" onClick={onClose} aria-label="Cerrar"><X size={18} /></button>
        {err && <div className="empty-state">No se pudo cargar el clúster. {err}</div>}
        {!d && !err && <div className="loading"><div className="spinner" />Cargando clúster…</div>}
        {d && (
          <>
            <div className="v2-dhead">
              <Img src={d.image} alt={d.canonical_title} className="v2-dimg" />
              <div>
                <div className="v2-eyebrow">{d.level === 'FAMILY' ? 'Familia' : 'Producto'} #{d.cluster_id} · build {d.build_version}</div>
                <h2>{d.canonical_title || 'Sin título'}</h2>
                <div className="chips">
                  {w?.is_candidate && <CandidateBadge rank={w.rank} />}
                  <TierBadge tier={d.competition_tier} />
                  {showStatus(w, d.n_suppliers) && <StatusBadge status={w.verification_status} basis={w.verification_basis} />}
                  {d.dominio_uso && <span className="chip">{dominioLabel(d.dominio_uso)}</span>}
                  {(d.concept_name || d.concept_key) && <span className="chip">{d.concept_name || d.concept_key}</span>}
                </div>
                {d.parent && (
                  <button className="v2-link" onClick={() => setId(d.parent.cluster_id)}>
                    Familia: {d.parent.canonical_title} <ChevronRight size={13} />
                  </button>
                )}
              </div>
            </div>

            <div className="v2-stats">
              <Stat k="Proveedores vistos" v={fmtN(d.n_suppliers)} sub={verifiedSub} />
              <Stat k="Listados" v={fmtN(d.n_listings)} />
              <Stat k="Precio" v={priceRange(d.price_min, d.price_max)} sub={d.price_median != null ? `mediana ${money(d.price_median)}` : null} />
              {w && <Stat k="Puntaje" v={num(w.winner_score, 3)} sub={w.is_candidate && w.rank ? `candidato #${fmtN(w.rank)}` : 'no candidato'} />}
              {w && <Stat k="Margen s/ proveedor" v={marginPct(w.margin_est)} sub="sale del sugerido: no verificado" />}
              {d.coherence_mean != null && <Stat k="Coherencia" v={num(d.coherence_mean)} sub={`mín ${num(d.coherence_min)}`} />}
            </div>
            {w && <div className="v2-dpbar"><PBar p={w.p_low_saturation} upper={w.s_upper90} /></div>}
            {w?.explorer && (
              <div className="sx-dp" title="Explorador por saturación (sat-v1): probabilidad de que lo vendan como máximo m proveedores">
                {['1', '2', '3', '4'].map((m) => (
                  <span key={m} className={`chip ${w.explorer.view_m != null && w.explorer.view_m <= Number(m) ? 'margin' : ''}`}>
                    P(S≤{m}) {pct(w.explorer.p_le?.[m])}
                  </span>
                ))}
                {w.explorer.s_ci90 && <span className="chip">probable: {w.explorer.s_ci90[0] === w.explorer.s_ci90[1]
                  ? fmtN(w.explorer.s_ci90[0]) : `${fmtN(w.explorer.s_ci90[0])}–${fmtN(w.explorer.s_ci90[1])}`} proveedores (90 %)</span>}
                {w.explorer.demand_users > 0 && <span className="chip sx-demand">{plural(w.explorer.demand_users, 'dropshipper', 'dropshippers')} con inventario · {fmtN(w.explorer.demand_units)} u. salieron</span>}
                {w.explorer.peer_cost_median != null && (
                  <span className="chip" title="D-472 (a): lo que cobran otros proveedores por productos parecidos (mediana)">
                    costo {money(w.explorer.sale_price)} · parecidos {money(w.explorer.peer_cost_median)} ({fmtN(w.explorer.n_peers)})
                    {w.explorer.price_position != null && ` · más caro que el ${pct(w.explorer.price_position)}`}
                  </span>
                )}
                {w.explorer.markup_warning && <span className="chip sx-markup">sugerido &gt; 5 × costo: casi seguro inflado, verifica el precio de mercado</span>}
              </div>
            )}

            {w?.trends && (
              <section className="v2-sec" title="Google Trends (tr-v1): interés en Colombia frente a un término ancla, pendiente, temporada y búsquedas en ascenso. Solo informa: no cambia el orden">
                <TrendsLine t={w.trends} long />
              </section>
            )}

            {w?.market && (
              <section className="v2-sec" title="Competidores reales (comp-v0): tiendas que ya venden este producto en Colombia, su precio, píxeles de anuncios y el precio sugerido con margen. Solo informa: no cambia el orden">
                <MarketLine m={w.market} long />
              </section>
            )}

            {w?.type_competition && (
              <section className="v2-sec" title="Competencia del tipo (tipo-v1): proveedores que venden productos del mismo tipo con título parecido, aunque no sean el mismo modelo">
                <TypeLine t={w.type_competition} long />
                {w.type_competition.examples?.length > 0 && (
                  <ul className="sx-type-examples">
                    {w.type_competition.examples.map((e) => (
                      <li key={e.product_id}>{e.title || `#${e.product_id}`} <span className="v2-muted">· parecido {pct(e.sim)}</span></li>
                    ))}
                  </ul>
                )}
              </section>
            )}

            {d.children.length > 0 && (
              <section className="v2-sec">
                <h4><ListTree size={14} />Clústeres de producto ({d.n_children})</h4>
                <div className="v2-rows">
                  {d.children.map((c) => (
                    <button key={c.cluster_id} className="v2-row v2-row-btn" onClick={() => setId(c.cluster_id)}>
                      <Img src={c.image} className="v2-thumb" />
                      <span className="v2-row-title">{c.canonical_title}</span>
                      <TierBadge tier={c.competition_tier} />
                      <span className="v2-muted">{fmtN(c.n_suppliers)} prov.</span>
                      {c.winner?.is_candidate && <CandidateBadge rank={c.winner.rank} />}
                      {showStatus(c.winner, c.n_suppliers) && <StatusBadge status={c.winner.verification_status} basis={c.winner.verification_basis} />}
                      <ChevronRight size={14} />
                    </button>
                  ))}
                </div>
              </section>
            )}

            <section className="v2-sec">
              <h4><Users size={14} />Listados ({fmtN(d.n_members)}{d.members.length < d.n_members ? `, ${fmtN(d.members.length)} mostrados` : ''})</h4>
              <div className="v2-rows">
                {d.members.map((m) => (
                  <div key={m.id} className="v2-row">
                    <Img src={m.image} className="v2-thumb" />
                    <span className="v2-row-title" title={m.title}>{m.title}<small>#{m.id}</small></span>
                    <span className="v2-row-sup" title={`proveedor ${m.supplier_id}`}>{m.supplier}</span>
                    <b className="v2-row-price">{money(m.price)}</b>
                    <span className={`v2-join j-${m.join_method}`} title={m.join_confidence != null ? `confianza ${num(m.join_confidence)}` : ''}>
                      {JOIN_LABEL[m.join_method] || m.join_method}{m.join_confidence != null && ` · ${num(m.join_confidence)}`}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            {d.level === 'PRODUCT' && (
              <section className="v2-sec">
                <h4><Link2 size={14} />Posibles duplicados fuera del clúster</h4>
                {!ev.available.candidate_pairs ? (
                  <p className="v2-muted">Tabla <code>candidate_pairs</code> no disponible todavía.</p>
                ) : ev.outside_candidates.length === 0 ? (
                  <p className="v2-muted">Sin vecinos candidatos de otros proveedores.</p>
                ) : (
                  <>
                  <p className="v2-muted v2-hint">
                    El porcentaje es cuánto se parecen la foto o el título, no la probabilidad de que sea el mismo
                    producto. Si el modelo de pares puntuó el par, su probabilidad va aparte.
                  </p>
                  <div className="v2-rows">
                    {ev.outside_candidates.map((o) => {
                      const r = resemblance(o)
                      const dec = decisionText(o.decision)
                      return (
                      <div key={o.product.id} className="v2-row v2-row-wrap">
                        <Img src={o.product.image} className="v2-thumb" />
                        <span className="v2-row-title" title={o.product.title}>{o.product.title}<small>#{o.product.id} · {o.product.supplier} · {money(o.product.price)}</small></span>
                        <span className="v2-strength" title={r.title}>{r.main}{r.other && <small className="v2-muted"> · {r.other}</small>}</span>
                        <span className="v2-muted">{o.other_cluster_id ? `en clúster #${o.other_cluster_id}` : 'sin clúster'}</span>
                        {(dec.band || dec.p) && (
                          <div className="v2-row-full v2-muted">
                            {dec.band}
                            {dec.p && <span className="v2-sig" title="Probabilidad calibrada del modelo de pares que usó este build (pair_decisions.p_same)">{dec.p}</span>}
                          </div>
                        )}
                        <div className="v2-row-full"><SignalChips s={o.signals} /></div>
                      </div>
                      )
                    })}
                  </div>
                  </>
                )}
              </section>
            )}

            {/* A single-listing cluster has no pair of members: the block would only show its title (H-154). */}
            {(d.n_members > 1 || ev.labels.length > 0 || ev.judgments.length > 0) && (
            <section className="v2-sec">
              <h4><Gavel size={14} />Evidencia entre miembros</h4>
              {!ev.available.candidate_pairs && !ev.available.pair_judgments && ev.labels.length === 0 && (
                <p className="v2-muted">Sin tablas de evidencia (<code>candidate_pairs</code>, <code>pair_judgments</code>) en esta base.</p>
              )}
              {ev.pair_signals.length > 0 && (
                <table className="v2-table">
                  <thead><tr><th>Par</th><th>Señales</th><th>Carriles</th></tr></thead>
                  <tbody>
                    {ev.pair_signals.slice(0, 40).map((s) => (
                      <tr key={`${s.pid_a}-${s.pid_b}`}>
                        <td className="v2-mono">#{s.pid_a} ↔ #{s.pid_b}</td>
                        <td><SignalChips s={s} /></td>
                        <td className="v2-muted">{(s.lanes || []).join(', ')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {ev.judgments.length > 0 && (
                <ul className="v2-judg">
                  {ev.judgments.map((j, i) => (
                    <li key={i}>
                      <span className={`v2-verdict v-${j.same_product ? 'SAME' : 'DIFFERENT'}`}>{j.relation || (j.same_product ? 'SAME' : 'DIFFERENT')}</span>
                      <span className="v2-mono">#{j.pid_a} ↔ #{j.pid_b}</span>
                      <span className="v2-muted">{j.model} · {j.mode} · conf {num(j.confidence)}</span>
                      {j.reasoning && <p>{j.reasoning}</p>}
                    </li>
                  ))}
                </ul>
              )}
              {ev.labels.length > 0 && (
                <ul className="v2-judg">
                  {ev.labels.map((l) => (
                    <li key={l.id}>
                      <span className={`v2-verdict v-${l.label}`}>{LABEL_SHORT[l.label] || l.label}</span>
                      <span className="v2-mono">#{l.pid_a} ↔ #{l.pid_b}</span>
                      <span className="v2-muted">{l.source} · {l.labeled_by || '—'}</span>
                      {l.notes && <p>{l.notes}</p>}
                    </li>
                  ))}
                </ul>
              )}
              {ev.available.candidate_pairs && ev.pair_signals.length === 0 && d.members.length > 1 && (
                <p className="v2-muted">Ningún par de miembros aparece en <code>candidate_pairs</code>.</p>
              )}
            </section>
            )}

            {w && (
              <section className="v2-sec">
                <h4><Gavel size={14} />Bitácora de verificación</h4>
                {w.verification_log.length === 0 ? (
                  <p className="v2-muted">Aún no verificado: ningún par dudoso pasó por el juez.</p>
                ) : (
                  <ul className="v2-log">{w.verification_log.map((e, i) => <LogEntry key={i} e={e} />)}</ul>
                )}
                {Object.keys(w.breakdown || {}).length > 0 && (
                  <details className="v2-breakdown">
                    <summary>Desglose del puntaje</summary>
                    <pre>{JSON.stringify(w.breakdown, null, 2)}</pre>
                  </details>
                )}
              </section>
            )}
          </>
        )}
      </aside>
    </div>
  )
}
