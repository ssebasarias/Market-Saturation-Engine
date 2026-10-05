// Sonda de pauta en Meta meta-v0 (agente-meta-2; D-670…D-674, propuestas). MSE nunca consulta a Meta: el botón «Ver en
// Meta» abre la Biblioteca de anuncios en el navegador de la persona (país CO, anuncios activos, frase exacta de la
// consulta del concepto o del título limpio) y el mini formulario guarda lo que ella ve. Solo informa: no cambia el
// orden ni los filtros.
import { useState } from 'react'
import { ExternalLink, Megaphone, Pencil, Check } from 'lucide-react'
import { postAdProbe } from '../../api.js'
import { fmtN } from './shared.jsx'

const PAUTA_LABEL = { ninguna: 'sin anuncios', baja: 'pauta baja', media: 'pauta media', alta: 'pauta alta' }
const WHO_KEY = 'mse.meta.probed_by'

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

export function MetaProbe({ meta, clusterId, buildVersion }) {
  const [m, setM] = useState(meta)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [f, setF] = useState({ active_ads: '', advertisers: '', oldest_ad_date: '', uses_video: '', notes: '', probed_by: storedWho() })
  if (!m || !m.url) return null
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))

  async function save(e) {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const r = await postAdProbe({ ...f, query: m.query, cluster_id: clusterId, build_version: buildVersion })
      storeWho(f.probed_by)
      setM({ ...m, ...(r.meta || {}), consulted: true })
      setOpen(false)
      setF((s) => ({ ...s, active_ads: '', advertisers: '', oldest_ad_date: '', uses_video: '', notes: '' }))
    } catch (ex) {
      setErr(String(ex.message || ex).replace(/^POST \S+ -> /, ''))
    } finally {
      setBusy(false)
    }
  }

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
      )}
    </div>
  )
}
