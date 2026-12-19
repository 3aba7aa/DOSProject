# Measurement results

## Experiment 1: average response time (ms), 200 requests each

| Configuration | query (info) | buy (purchase) |
|---|---|---|
| with cache | 3.72 | 29.76 |
| without cache | 6.08 | 29.88 |

Caching reduces average query latency by 38.8%. Buy requests are writes and are never served from the cache, so they are unaffected.

## Experiment 2: cache consistency tests
- PASS: repeat query is served from cache and unchanged
- PASS: after a buy, cached item was invalidated and shows stock-1
- PASS: price update at replica 1 invalidates the cache
- PASS: new-stock arrival at replica 2 invalidates the cache
- PASS: both catalog replicas hold identical data for all items

| Operation | avg latency (ms) |
|---|---|
| query, cache hit | 3.73 |
| query, cache miss (after invalidation) | 5.9 |
| invalidate request (front end) | 3.8 |
| catalog read (no consistency work) | 4.72 |
| catalog write (invalidate + local write + replicate to peer) | 11.14 |

Miss penalty vs hit: +2.17 ms. Consistency overhead of a write vs a read: +6.42 ms.

All consistency checks passed.
