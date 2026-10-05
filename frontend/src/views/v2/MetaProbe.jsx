// Sonda de pauta en Meta meta-v0 (agente-meta-2; D-670…D-671, propuestas). MSE nunca consulta a Meta: el botón «Ver en
// Meta» abre la Biblioteca de anuncios en el navegador de la persona (país CO, anuncios activos, frase exacta de la
// consulta del concepto o del título limpio) y el mini formulario guarda lo que ella ve. Solo informa: no cambia el
// orden ni los filtros.
import { useEffect, useState } from 'react'
import { ExternalLink, Megaphone, Pencil, Check } from 'lucide-react'
import { fetchMetaQueue, postAdProbe, postMetaQueue } from '../../api.js'
import { fmtN } from './shared.jsx'

const PAUTA_LABEL = { ninguna: 'sin anuncios', baja: 'pauta baja', media: 'pauta media', alta: 'pauta alta' }
const WHO_KEY = 'mse.meta.probed_by'
const EMPTY = { active_ads: '', advertisers: '', oldest_ad_date: '', uses_video: '', notes: '' }

function storedWho() {
  try { return window.localStorage.getItem(WHO_KEY) || '' } catch { return '' }
}
function storeWho(v) {
  try { window.localStorage.setItem(WHO_KEY, v) } catch { /* sin almacenamiento: no pasa nada */ }
}

export function MetaSummary({ m }) {
  const p = m.probe
  if (!p) return <span className="v2-muted">sin consultar</span>
  const day = (p.probed_at || '').slice(0, 10)
  return (
    <span title={`Anotado a mano el ${day}${p.probed_by ? ` por ${p.probed_by}` : ''}. «Anuncios» es la cabecera «~N resultados» de la Biblioteca: cuenta creativos, no anunciantes. Es una cota inferior: la Biblioteca pierde anuncios.${p.notes ? ` Notas: ${p.notes}` : ''}`}>
      <b className={`sx-meta-${p.pauta || 'na'}`}>{PAUTA_LABEL[p.pauta] || 'anotado'}</b>
      {p.advertisers != null && <> · {fmtN(p.advertisers)} anunciantes</>}
      {p.active_ads != null && <> · ~{fmtN(p.active_ads)} anuncios</>}
      {p.age_days != null && <> · el más viejo, {fmtN(p.age_days)} d</>}
      {p.uses_video && <> · con video</>}
      <span className="v2-muted"> · {day}{m.n_probes > 1 ? ` (${m.n_probes} consultas)` : ''}</span>
    </span>
  )
}

// Formulario de la sonda: lo usan la tarjeta («Anotar») y la cola («Abrir siguiente»).
export function MetaForm({ query, clusterId, buildVersion, onSaved }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [f, setF] = useState({ ...EMPTY, probed_by: storedWho() })
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))

  async function save(e) {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const r = await postAdProbe({ ...f, query, cluster_id: clusterId, build_version: buildVersion })
      storeWho(f.probed_by)
      setF((s) => ({ ...s, ...EMPTY }))
      onSaved?.(r)
    } catch (ex) {
      setErr(String(ex.message || ex).replace(/^POST \S+ -> /, ''))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="sx-metaform" onSubmit={save}>
      <label>Anuncios activos (~N resultados)
        <input type="number" min="0" inputMode="numeric" value={f.active_ads} onChange={set('active_ads')} />
      </label>
      <label>Anunciantes distintos
        <input type="number" min="0" inputMode="numeric" value={f.advertisers} onChange={set('advertisers')} />
      </label>
      <label>Anuncio más antiguo (inicio)
        <input type="date" value={f.oldest_ad_date} onChange={set('oldest_ad_date')} />
      </label>
      <label>¿Usa video?
        <select value={f.uses_video} onChange={set('uses_video')}>
          <option value="">no sé</option><option value="true">sí</option><option value="false">no</option>
        </select>
      </label>
      <label className="wide">Notas (ángulo, precio, WhatsApp o tienda…)
        <input type="text" maxLength={500} value={f.notes} onChange={set('notes')} />
      </label>
      <label>Quién
        <input type="text" maxLength={80} value={f.probed_by} onChange={set('probed_by')} placeholder="tu nombre" />
      </label>
      <div className="sx-metaform-foot">
        <button type="submit" className="sx-meta-btn" disabled={busy}><Check size={12} /> {busy ? 'Guardando…' : 'Guardar'}</button>
        {err && <span className="sx-meta-err">{err}</span>}
      </div>
    </form>
  )
}

export function MetaProbe({ meta, clusterId, buildVersion }) {
  const [m, setM] = useState(meta)
  const [open, setOpen] = useState(false)
  if (!m || !m.url) return null
  return (
    <div className="sx-metabox" data-meta-query={m.query}>
      <div className="sx-metabox-head">
        <Megaphone size={13} />
        <span className="sx-metabox-sum">Meta (CO): <MetaSummary m={m} /></span>
      </div>
      <div className="sx-metabox-actions">
        <a className="sx-meta-btn" href={m.url} target="_blank" rel="noopener noreferrer"
          title={`Abre la Biblioteca de anuncios de Meta en tu navegador: Colombia, anuncios activos, frase exacta «${m.query}». MSE no consulta a Meta: tú miras y anotas.`}>
          <ExternalLink size={12} /> Ver en Meta
        </a>
        <button type="button" className="sx-meta-btn ghost" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
          <Pencil size={12} /> {open ? 'Cerrar' : m.consulted ? 'Anotar otra vez' : 'Anotar'}
        </button>
        <span className="v2-muted sx-metabox-q" title="La consulta es la misma de Google Trends: la búsqueda de concepto o el título limpio">«{m.query}»</span>
      </div>
      {open && (
        <MetaForm query={m.query} clusterId={clusterId} buildVersion={buildVersion}
          onSaved={(r) => { setM({ ...m, ...(r.meta || {}), consulted: true }); setOpen(false) }} />
      )}
    </div>
  )
}

// Cola diaria (D-671, propuesta): los primeros del orden «éxito» con concepto no saturado y sin consultar. «Abrir
// siguiente» abre la Biblioteca en otra pestaña (un clic de la persona) y deja listo el formulario; MSE no consulta a Meta.
export function MetaQueue() {
  const [q, setQ] = useState(null)
  const [cur, setCur] = useState(null)
  const [show, setShow] = useState(false)
  const [fail, setFail] = useState(false)

  const load = () => fetchMetaQueue({ limit: 100 }).then((d) => { setQ(d); setFail(false); return d }).catch(() => { setFail(true); return null })
  useEffect(() => { load() }, [])
  if (fail || !q) return null
  const items = q.results || []

  function openItem(item) {
    setCur(item)
    if (item) window.open(item.url, '_blank', 'noopener,noreferrer')
  }
  async function skip() {
    if (!cur) return
    await postMetaQueue({ query: cur.query, action: 'saltar' }).catch(() => {})
    const d = await load()
    openItem((d?.results || [])[0] || null)
  }
  async function saved() {
    await load()
    setCur(null)
  }

  return (
    <div className="sx-metaqueue">
      <div className="sx-metaqueue-head">
        <Megaphone size={14} />
        <b>Cola de Meta</b>
        <span className="v2-muted">{items.length} por consultar (orden «éxito», concepto no saturado) · {q.counts?.hecha || 0} hechas</span>
        <button type="button" className="sx-meta-btn" disabled={!items.length} onClick={() => openItem(items[0])}>
          <ExternalLink size={12} /> Abrir siguiente
        </button>
        <button type="button" className="sx-meta-btn ghost" onClick={() => setShow((v) => !v)}>{show ? 'Ocultar lista' : 'Ver lista'}</button>
      </div>
      {cur && (
        <div className="sx-metaqueue-cur">
          <div><b>#{cur.position ?? '—'} · {cur.title}</b> <span className="v2-muted">· {cur.category || 'sin categoría'} · «{cur.query}»</span></div>
          <div className="v2-muted">Se abrió la Biblioteca en otra pestaña (CO, activos, frase exacta). Mira hasta 30 tarjetas, cuenta las páginas distintas y anota:</div>
          <MetaForm key={cur.query} query={cur.query} clusterId={cur.cluster_id} buildVersion={cur.build_version} onSaved={saved} />
          <button type="button" className="sx-meta-btn ghost" onClick={skip}>Saltar y abrir otra</button>
        </div>
      )}
      {show && (
        <ol className="sx-metaqueue-list">
          {items.map((i) => (
            <li key={i.query}>
              <a href={i.url} target="_blank" rel="noopener noreferrer">«{i.query}»</a>
              <span className="v2-muted"> · #{i.position ?? '—'} · {i.title}{i.category ? ` · ${i.category}` : ''}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
