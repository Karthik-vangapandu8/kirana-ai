# Incident 03: Connection Pool Exhaustion & macOS somaxconn Limit
- **Load Test:** 200 concurrent users.
- **Bottleneck 1 (Per-request DB connections):** Dropped to 176/200 OK (24 failed) due to opening/closing new PostgreSQL connections per request.
- **Bottleneck 2 (PoolError):** Adding ThreadedConnectionPool(minconn=5, maxconn=20) without waiting caused 88/200 OK (112 failed) because getconn() fails immediately when exhausted.
- **Fix:** Added threading.Semaphore(20) so excess requests wait briefly instead of crashing, and raised request_queue_size to 512.
- **Result:** 187/200 OK in ~1.45s. Remaining 13 ConnectionResetError hits are capped by macOS kern.ipc.somaxconn (default 128).
