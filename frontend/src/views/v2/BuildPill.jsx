// Header pill: which v2 build the API shows by default and whether it is published (D-170).
import { useEffect, useState } from 'react'
import { Layers } from 'lucide-react'
import { fetchBuildsV2 } from '../../api.js'
import { buildBadge } from './buildStatus.js'

export default function BuildPill() {
  const [b, setB] = useState(null)
  useEffect(() => {
    const ctrl = new AbortController()
    fetchBuildsV2({ signal: ctrl.signal }).then(setB).catch(() => {})
    return () => ctrl.abort()
  }, [])
  const badge = buildBadge(b?.current)
  if (!badge) return null
  return (
    <span className={`nav-pill v2-build-pill ${badge.tone}`} title={badge.title}>
      <Layers size={12} style={{ verticalAlign: '-2px', marginRight: 5 }} /><span className="v2-pill-word">build </span><b>{b.current.build_version}</b> · {badge.label}
    </span>
  )
}
