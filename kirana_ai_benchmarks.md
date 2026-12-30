# kirana-ai — Benchmark Results

A single source of truth for all measured load-test, failover, and LLM latency benchmarks across versions.

---

## 1. Core Backend Scaling (200 Concurrent Users)

| Version | Setup | Total Time | Traffic Split | Redis Hits | Postgres Hits | Failed |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **v0.2.1** | 1 server + Postgres + Pool + Semaphore | `1.447s` | — | 0 | 187 | 13 (`ConnectionResetError`) |
| **v0.3.0** | 1 server + Redis Cache-Aside | `1.049s` | — | 183 | 2 | 15 (`ConnectionResetError`) |
| **v0.4.0** | Nginx + 2 servers (`8001`/`8002`) + Redis | `0.957s` | `100 / 100` | 195 | 5 | `0` |

### Key Takeaways
- **Horizontal Scaling & Burst Absorption:** Adding Nginx in front of two stateless workers dropped `ConnectionResetError` failures from **15 → 0** with an exact **50/50 split**.
- **Read Offloading:** Redis Cache-Aside reduced PostgreSQL reads from **187 → 2–5** (~97–99% reduction).
- **Zero-Downtime Failover:** Killing port `8001` mid-flight resulted in **6/6** subsequent requests succeeding cleanly via port `8002`.

---

## 2. AI / RAG Endpoint (`/ask` — Gemini 3.5 Flash-Lite)

| Version | Request Type | Server Port | Source | Latency | Tokens Used | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **v0.5.0** | Initial Grounded Call (Cold) | `8001` | `postgres-db` + Gemini | `1293.9 ms` | Yes | First live RAG test (`2 Maggi + 1 Tata Salt = Rs. 56`) |
| **v0.5.0** | Cache Miss (Cold) | `8002` | `postgres-db` + Gemini | `785.3 ms` | Yes | Populated shared Redis key (`ex=60`) |
| **v0.5.0** | Cache Hit (Warm) | `8001` | `redis-prompt-cache` | `5.28 ms` | **0** | **~149x faster** (~99.3% latency drop); cross-worker hit |

### Key Takeaways
- **Cross-Worker Cache Sharing:** Port `8002` wrote the Gemini response to Redis; port `8001` immediately served the cached hit without calling the LLM.
- **Cost & Latency Control:** Prompt caching in Redis eliminates repeat token spend and keeps repeat-query latency in single-digit milliseconds.

---

## 3. Upcoming Benchmarks (Placeholders)

| Chapter | Feature | Metric to Measure | Result |
| :--- | :--- | :--- | :--- |
| **Ch 6** | Async Queue / Workers | HTTP response time vs. background job completion | *Pending* |
| **Ch 6** | Rate Limiting / Fallbacks | Behavior under LLM timeout / 429 spike | *Pending* |
| **Ch 7** | Kubernetes (Local Cluster) | Self-healing recovery time & replica autoscaling | *Pending* |