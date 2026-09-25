import { test } from 'node:test'
import assert from 'node:assert/strict'
import { SKIP_CAP, canAct, createLatest, refillOutcome, skipKeys } from './reviewQueue.js'

const keys = (n, p = 's') => Array.from({ length: n }, (_, i) => `${p}${i}`)

test('labelled pairs never use the skip cap; queued and in-flight labels always go', () => {
  const { keys: k, truncated } = skipKeys({ skipped: ['a', 'b'], pending: ['c'], queued: ['d', 'e'] })
  assert.deepEqual(new Set(k), new Set(['a', 'b', 'c', 'd', 'e']))
  assert.equal(truncated, false)
})

test('over the cap the oldest skipped pairs are dropped and the list says so', () => {
  const skipped = keys(SKIP_CAP + 20)
  const { keys: k, truncated } = skipKeys({ skipped, queued: ['q1', 'q2'] })
  assert.equal(k.length, SKIP_CAP)
  assert.ok(k.includes('q1') && k.includes('q2'))
  assert.ok(k.includes(`s${SKIP_CAP + 19}`) && !k.includes('s0'))
  assert.equal(truncated, true)
})

test('duplicates are sent once', () => {
  const { keys: k } = skipKeys({ skipped: ['x', 'x', 'y'], pending: ['y'], queued: ['x'] })
  assert.deepEqual(k.sort(), ['x', 'y'])
})

test('only an empty answer exhausts the queue; an answer of already-seen pairs is the skip limit', () => {
  assert.equal(refillOutcome(0, 0), 'exhausted')
  assert.equal(refillOutcome(20, 0), 'stalled')
  assert.equal(refillOutcome(20, 3), 'ok')
})

test('shortcuts act only on a visible pair without an error', () => {
  assert.equal(canAct({ pair: { key: '1-2' } }), true)
  assert.equal(canAct({ pair: null }), false)
  assert.equal(canAct({ pair: { key: '1-2' }, error: 'GET -> 500' }), false)
})

test('a stale response is not committed', () => {
  const latest = createLatest()
  const first = latest.next()
  const second = latest.next()
  assert.equal(first(), false)
  assert.equal(second(), true)
  latest.cancel()
  assert.equal(second(), false)
})
