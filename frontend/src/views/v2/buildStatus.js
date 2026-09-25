// Build shown by the API by default and its registry status (D-125, D-170). Pure: `npm test`.
export const BUILD_STATUS_LABEL = {
  published: 'publicado',
  ready: 'listo, sin publicar',
  building: 'construyéndose',
  failed: 'fallido',
}

const WHY = {
  published: 'Build publicado con «py manage.py publish_build».',
  latest_ready_with_winners: 'No hay build publicado: se muestra el más reciente que terminó y tiene ganadores.',
  latest_ready: 'No hay build publicado ni con ganadores: se muestra el más reciente que terminó.',
  demo: 'Solo existe la semilla de demostración.',
  requested: 'Build pedido explícitamente con ?build=.',
}

// { text, label, tone: 'ok' | 'warn' | 'bad', title } for the header pill, or null without a build.
export function buildBadge(current) {
  if (!current || !current.build_version) return null
  const st = current.status
  const label = st
    ? (BUILD_STATUS_LABEL[st] || st)
    : (current.build_version === 'demo' ? 'demostración' : 'sin registro')
  const tone = st === 'published' ? 'ok' : (st === 'building' || st === 'failed') ? 'bad' : 'warn'
  const when = current.published_at ? ` Publicado: ${String(current.published_at).slice(0, 16).replace('T', ' ')}.` : ''
  const title = `${WHY[current.selection] || ''}${when}`.trim()
  return { text: `build ${current.build_version} · ${label}`, label, tone, title }
}
