import type { EventEnvelope } from '../core/types.js'
import type { EventStore } from '../event/store.js'

// The consumer supplies its last independently confirmed position. This reader
// neither advances that position nor authorizes replay of any external effect.
type Position = Pick<EventEnvelope, 'stream_id' | 'sequence' | 'self_hash'>

export async function readAfterConfirmed(
  store: Pick<EventStore, 'getSince'>,
  confirmed: Position,
): Promise<readonly EventEnvelope[]> {
  if (typeof confirmed.sequence !== 'bigint' || confirmed.sequence < 0n ||
      confirmed.sequence > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error('Invalid confirmed sequence')
  }
  // getSince includes the anchor. Require it even when the suffix is empty.
  const [anchor, ...pending] = await store.getSince(confirmed.sequence)
  if (!anchor || anchor.stream_id !== confirmed.stream_id ||
      anchor.sequence !== confirmed.sequence || anchor.self_hash !== confirmed.self_hash) {
    throw new Error('Unconfirmed event cursor')
  }
  let prior = anchor
  for (const event of pending) {
    if (event.stream_id !== confirmed.stream_id || event.sequence !== prior.sequence + 1n ||
        event.prev_hash !== prior.self_hash) {
      throw new Error('Discontinuous event stream')
    }
    prior = event
  }
  return Object.freeze(pending)
}
