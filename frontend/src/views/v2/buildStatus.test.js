import { test } from 'node:test'
import assert from 'node:assert/strict'
import { buildBadge } from './buildStatus.js'

test('published build is ok and says so', () => {
  const b = buildBadge({ build_version: 'cv2.2', status: 'published', selection: 'published', published_at: '2026-09-25T10:40:00Z' })
  assert.equal(b.text, 'build cv2.2 · publicado')
  assert.equal(b.tone, 'ok')
  assert.match(b.title, /publish_build/)
  assert.match(b.title, /2026-09-25 10:40/)
})

test('a fallback build is a warning, building/failed are errors, unregistered and demo are named', () => {
  assert.equal(buildBadge({ build_version: 'cv2.3', status: 'ready', selection: 'latest_ready_with_winners' }).tone, 'warn')
  assert.equal(buildBadge({ build_version: 'x', status: 'building', selection: 'requested' }).tone, 'bad')
  assert.equal(buildBadge({ build_version: 'x', status: 'failed', selection: 'requested' }).label, 'fallido')
  assert.equal(buildBadge({ build_version: 'cv2.0', status: null, selection: 'latest_ready' }).label, 'sin registro')
  assert.equal(buildBadge({ build_version: 'demo', status: null, selection: 'demo' }).label, 'demostración')
})

test('no build, no pill', () => {
  assert.equal(buildBadge(null), null)
  assert.equal(buildBadge({ build_version: null }), null)
})
