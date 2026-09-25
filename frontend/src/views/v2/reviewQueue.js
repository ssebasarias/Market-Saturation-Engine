// Bookkeeping of the "Revisión de pares" queue (review 2, H-195). Pure: `npm test`.

// Keys the client sends in ?skip= (the API accepts up to 500; the URL stays short with 300).
export const SKIP_CAP = 300

// ?skip= keys: only what the server cannot exclude by itself. Labelled pairs are excluded server-side
// once their POST lands, so they do not use the cap; the pairs already queued and the labels still in
// flight always go; the rest of the room holds the most recent skipped pairs. `truncated` says that
// older skipped pairs were left out (the server may serve them again).
export function skipKeys({ skipped = [], pending = [], queued = [] } = {}, cap = SKIP_CAP) {
  const seen = new Set()
  const must = []
  for (const k of [...queued, ...pending]) if (!seen.has(k)) { seen.add(k); must.push(k) }
  const rest = []
  for (const k of skipped) if (!seen.has(k)) { seen.add(k); rest.push(k) }
  const room = Math.max(0, cap - must.length)
  const kept = room > 0 ? rest.slice(-room) : []
  return { keys: [...kept, ...must].slice(-cap), truncated: kept.length < rest.length || must.length > cap }
}

// What a refill answer means. Only an empty answer means the strategy has no pairs left; pairs that
// were all seen already (the skip list could not name them all) mean the skip limit was reached.
export function refillOutcome(received, fresh) {
  if (!received) return 'exhausted'
  if (!fresh) return 'stalled'
  return 'ok'
}

// Shortcuts and buttons act only on a pair the owner can see (H-133, H-187, H-195).
export function canAct({ pair, error } = {}) {
  return Boolean(pair) && !error
}

// A monotonic request token: only the newest request may commit its answer (stale responses, H-195).
export function createLatest() {
  let seq = 0
  return {
    next() { const my = ++seq; return () => my === seq },
    cancel() { seq += 1 },
  }
}
