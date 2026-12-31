# kirana-ai

An e-commerce storefront and AI shopping assistant, scaled from a single crashing server to a distributed, multi-worker system.

Built with **FastAPI**, **PostgreSQL**, **Redis**, **Nginx**, and **Google Gemini** (`gemini-3.5-flash-lite` + `gemini-embedding-001`).

---

## Architecture Overview

Traffic enters through **Nginx** on port `8000` and is load-balanced **50/50** across stateless **Uvicorn/FastAPI** workers (`8001` and `8002`) sharing a single **Redis** cache and **PostgreSQL** database.

```text
Client → Nginx (:8000) → [ Uvicorn Worker :8001 | Uvicorn Worker :8002 ]
                                  │                        │
                                  ├── Tier 1: Redis Exact Cache (~5 ms)
                                  ├── Tier 2: Redis Semantic Cache + Quantity Guard (~0.6–1.0 s)
                                  └── Tier 3: Grounded RAG (Postgres/Redis Catalog → Gemini 3.5 Flash-Lite)
```

### Modular Structure (`app/`)
- **`config.py`** — Loads environment variables from `app/.env` (`DB_*`, `GEMINI_API_KEY`, model names, TTLs, and similarity thresholds).
- **`db.py`** — Manages the PostgreSQL `ThreadedConnectionPool` and shared Redis client.
- **`ai_cache.py`** — Handles `gemini-embedding-001` vector generation, cosine similarity matching, the **deterministic quantity guard**, and grounded `gemini-3.5-flash-lite` inference.
- **`main.py`** — Exposes the FastAPI routes and orchestrates the three-tier cache-aside lookup.

---

## Key Features

- **Horizontal Scaling & Failover:** Stateless workers behind Nginx handle 200 concurrent bursts with **0 failed requests** and zero-downtime failover when a worker exits mid-flight.
- **Three-Tier Caching Pipeline:**
  1. **Exact Match (`redis-prompt-cache`):** Serves identical questions directly from Redis in **~5 ms** with 0 LLM tokens.
  2. **Semantic Match (`redis-semantic-cache`):** Matches rephrased questions across workers using cosine similarity (threshold `0.88`) via `gemini-embedding-001`, bypassing PostgreSQL and the LLM.
  3. **Grounded RAG (`postgres-db` / `redis-cache`):** Feeds live catalog prices directly into `gemini-3.5-flash-lite` so answers stay anchored to real inventory.
- **Deterministic Quantity Guard:** Extracts normalized numbers and number-words (`"two"` → `"2"`) before accepting a semantic cache hit. Prevents high-similarity false positives (e.g., serving a `"2 Maggi"` total of `Rs. 56.0` for a `"3 Maggi"` query scored at `0.9882` similarity).

---

## Benchmark Snapshot

Full measured results live in [`BENCHMARKS.md`](./BENCHMARKS.md).

| Milestone | Highlight | Measured Result |
| :--- | :--- | :--- |
| **v0.4.0** | Nginx + 2 workers + Redis (200 concurrent users) | `0.957s`, `100 / 100` split, **0 failed**, 195 Redis / 5 Postgres hits |
| **v0.5.0** | Exact prompt cache hit (`/ask`) | `785.3 ms` → **`5.28 ms`** (~149× faster, 0 LLM tokens) |
| **v0.6.0** | Semantic cache hit across workers (`0.9503` similarity) | `5526.9 ms` → **`1048.73 ms`** (~5.3× faster, skipped DB & LLM) |
| **v0.6.0** | Quantity guard (`"2 Maggi"` vs `"3 Maggi"`) | Blocked stale `Rs. 56.0` (`0.9882` sim) → recalculated **`Rs. 70.0`** |

---

## Running Locally

### 1. Start Infrastructure (PostgreSQL, Redis, Nginx)
```bash
cd kirana-ai
docker compose up -d
```

### 2. Configure Environment (`app/.env`)
```env
DB_USER=kirana
DB_PASSWORD=kiranapass
DB_NAME=kirana_db
GEMINI_API_KEY=your_gemini_api_key
```

### 3. Start Stateless Workers (two terminals)
```bash
# Terminal 1
cd kirana-ai/app
PORT=8001 uvicorn main:app --host 0.0.0.0 --port 8001 --reload

# Terminal 2
cd kirana-ai/app
PORT=8002 uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

### 4. Test the Three-Tier Cache
```bash
# 1. Cold miss (seeds exact + semantic cache)
curl -s "http://127.0.0.1:8000/ask?q=I+want+2+Maggi+and+1+Tata+Salt,+what+is+the+total?" | python3 -m json.tool

# 2. Rephrased, same quantities (semantic cache hit)
curl -s "http://127.0.0.1:8000/ask?q=How+much+for+two+Maggi+noodles+and+one+Tata+salt?" | python3 -m json.tool

# 3. Different quantity (blocked by quantity guard, recalculated)
curl -s "http://127.0.0.1:8000/ask?q=I+want+3+Maggi+and+1+Tata+Salt,+what+is+the+total?" | python3 -m json.tool
```

---

## Roadmap
- [x] **v0.4.0** — Nginx load balancing, stateless workers, failover, and Redis cache-aside
- [x] **v0.5.0** — Grounded RAG `/ask` endpoint with exact prompt caching (`gemini-3.5-flash-lite`)
- [x] **v0.6.0** — Modular architecture, semantic caching (`gemini-embedding-001`), and quantity guard
- [ ] **v0.7.0** — Write operations (`PATCH /products/{id}/price`) with automatic Redis cache invalidation
- [ ] **v0.8.0** — Async queue / background workers, rate limiting, and LLM timeout fallbacks
- [ ] **v1.0.0** — Local Kubernetes deployment with self-healing and replica autoscaling