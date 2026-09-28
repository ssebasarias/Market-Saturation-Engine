// Texts of the «Posibles duplicados fuera del clúster» panel (D-472 (d), D-513).
// The big percentage is a RESEMBLANCE (cosine of the photos or of the titles), never a probability of being the
// same product: «reloj pulso acero» vs «reloj pulso acero» gives 93 % of title resemblance with a photo at 54 %.
// The calibrated probability of the pair scorer (pair_decisions.p_same of the cluster's build) goes apart, with
// its name.

const pct0 = (x) => `${Math.round(Number(x) * 100)} %`
const pctP = (x) => {
  const v = Number(x) * 100
  if (v > 0 && v < 1) return '< 1 %'
  return `${Math.round(v)} %`
}

const KIND_LABEL = { visual: 'foto', title: 'título' }

// strongest part first: { main: 'parecido de título 93 %', other: 'foto 54 %' | null, title: tooltip }
export function resemblance(o) {
  if (!o) return { main: '—', other: null, title: '' }
  let kind = o.strength_kind
  let v = o.visual_sim
  let t = o.title_sim
  if (!kind) { // an API without the split: say only «parecido» (still not a probability)
    return { main: `parecido ${pct0(o.strength ?? 0)}`, other: null,
      title: 'Parecido más fuerte entre foto y título (coseno). No es la probabilidad de ser el mismo producto.' }
  }
  const mainVal = kind === 'visual' ? (v ?? o.strength) : (t ?? o.strength)
  const otherKind = kind === 'visual' ? 'title' : 'visual'
  const otherVal = kind === 'visual' ? t : v
  return {
    main: `parecido de ${KIND_LABEL[kind]} ${pct0(mainVal)}`,
    other: otherVal == null ? `${KIND_LABEL[otherKind]} sin dato` : `${KIND_LABEL[otherKind]} ${pct0(otherVal)}`,
    title: 'Coseno de las fotos (SigLIP) o de los títulos (MiniLM / bge-m3): mide cuánto se parecen, '
      + 'no la probabilidad de que sea el mismo producto.',
  }
}

const BAND_TEXT = {
  ACCEPT: 'el build los unió',
  REJECT: 'el build los separó',
  GRAY: 'sin decidir en el build',
  SAME_SUPPLIER: 'mismo proveedor',
}

const REASON_TEXT = {
  LOW_SIGNAL: 'foto y título poco parecidos',
  NO_VISUAL_LOW_TITLE: 'sin foto y título poco parecido',
  PRICE_GAP: 'precio 4× distinto',
  SCORER_REJECT: 'modelo de pares',
  SCORER_ACCEPT: 'modelo de pares',
  JUDGE_DIFFERENT: 'juez',
  JUDGE_SAME: 'juez',
  HUMAN_DIFFERENT: 'etiqueta',
  HUMAN_SAME: 'etiqueta',
  GRAY_TOP_RANK: 'vecino de primer puesto',
}

// { band: 'el build los separó (foto y título poco parecidos)', p: 'prob. mismo producto (ps2) 1 %' | null }
export function decisionText(d) {
  if (!d) return { band: null, p: null }
  const why = REASON_TEXT[d.reason] || null
  const band = (BAND_TEXT[d.band] || d.band) + (why ? ` (${why})` : '')
  const p = d.p_same == null ? null : `prob. mismo producto${d.scorer_version ? ` (${d.scorer_version})` : ''} ${pctP(d.p_same)}`
  return { band, p }
}
