import { test } from 'node:test'
import assert from 'node:assert/strict'
import { decisionText, resemblance } from './outsideCandidate.js'

test('the percentage says which resemblance it is and never reads as a probability (D-513)', () => {
  // reloj Kairos (cv2.7, clúster 473323): 93 % of title, photo at 54 %
  const r = resemblance({ strength: 0.93, strength_kind: 'title', title_sim: 0.93, visual_sim: 0.54 })
  assert.equal(r.main, 'parecido de título 93 %')
  assert.equal(r.other, 'foto 54 %')
  assert.match(r.title, /no la probabilidad/)
  const v = resemblance({ strength: 0.68, strength_kind: 'visual', title_sim: null, visual_sim: 0.68 })
  assert.equal(v.main, 'parecido de foto 68 %')
  assert.equal(v.other, 'título sin dato')
})

test('an older API without the split still says «parecido», not a bare percentage', () => {
  const r = resemblance({ strength: 0.9 })
  assert.equal(r.main, 'parecido 90 %')
  assert.equal(r.other, null)
})

test('the calibrated probability of the scorer goes apart, with its name, and the build decision is named', () => {
  const d = decisionText({ band: 'REJECT', reason: 'LOW_SIGNAL', p_same: 0.012, scorer_version: 'ps2' })
  assert.equal(d.band, 'el build los separó (foto y título poco parecidos)')
  assert.equal(d.p, 'prob. mismo producto (ps2) 1 %')
  assert.equal(decisionText({ band: 'GRAY', reason: 'GRAY_VISUAL', p_same: 0.004, scorer_version: 'ps2' }).p,
    'prob. mismo producto (ps2) < 1 %')
  assert.deepEqual(decisionText(null), { band: null, p: null })
  assert.equal(decisionText({ band: 'GRAY', reason: 'GRAY_VISUAL', p_same: null }).p, null)
})
