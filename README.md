# kirana-ai

An e-commerce storefront and AI shopping assistant, scaled from a single crashing server to a distributed, containerized, self-healing microservice on Kubernetes.

Built with **FastAPI**, **PostgreSQL**, **Redis**, **Nginx**, **Docker**, **Kubernetes**, and **Google Gemini** (`gemini-3.5-flash-lite` + `gemini-embedding-001`).

---

## Architecture Overview

In local production mode, traffic enters through a **Kubernetes Service (`kirana-ai-service`)** on port `8000` and routes across stateless **Uvicorn/FastAPI** pods sharing external **Redis** and **PostgreSQL** instances via `host.docker.internal`, with credentials managed as a Kubernetes `Secret` (`kirana-env`).

```text
Client → Kubernetes Service (:8000) → [ Pod 1 (FastAPI) | Pod 2 (FastAPI) ]
                                             │                  │
                                             ├── Tier 1: Redis Exact Cache (~2.8–5 ms)
                                             ├── Tier 2: Redis Semantic Cache + Quantity Guard (~0.6–1.0 s)
                                             └── Tier 3: Grounded RAG (Postgres/Redis Catalog → Gemini 3.5 Flash-Lite)
```

*(Earlier milestones `v0.4.0`–`v0.6.0` also support running stateless workers directly behind **Nginx** on port `8000`.)*

### Modular Structure (`app/`)
- **`config.py`** — Loads environment variables from `app/.env` or Kubernetes `Secret` (`DB_*`, `REDIS_HOST`, `GEMINI_API_KEY`, model names, TTLs, and similarity thresholds).
- **`db.py`** — Manages the PostgreSQL `ThreadedConnectionPool` and shared Redis client.
- **`ai_cache.py`** — Handles `gemini-embedding-001` vector generation, cosine similarity matching, the **deterministic quantity guard**, and grounded `gemini-3.5-flash-lite` inference.
- **`main.py`** — Exposes the FastAPI routes and orchestrates the three-tier cache-aside lookup.
- **`Dockerfile`** — Containerizes the FastAPI/Uvicorn service for local Docker and Kubernetes deployment.

---

## Key Features

- **Kubernetes Self-Healing & Scaling:** Runs 2 stateless FastAPI replicas behind a Kubernetes `Service`. Verified automatic pod replacement on deletion while the surviving replica continues serving traffic with `0` restarts.
- **Horizontal Scaling & Failover:** Stateless workers behind Nginx handle 200 concurrent bursts with **0 failed requests** and zero-downtime failover when a worker exits mid-flight.
- **Three-Tier Caching Pipeline:**
  1. **Exact Match (`redis-exact-cache` / `redis-prompt-cache`):** Serves identical questions directly from Redis in **~2.8–5 ms** with 0 LLM tokens.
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
| **v0.7.0** | Kubernetes (`kind`) cold vs. warm exact cache | `4987.3 ms` (`postgres-db`) → **`2.81 ms`** (`redis-exact-cache`, ~1,775× faster) |
| **v0.7.0** | Kubernetes self-healing (`kubectl delete pod`) | Delete API call `1.516s`; surviving pod stayed `1/1 Running`, replacement reached `1/1 Running` automatically |

---

## Running on Kubernetes (Local `kind` / Docker Desktop)

### 1. Start Infrastructure (PostgreSQL & Redis)
```bash
docker compose up -d
```

### 2. Configure Environment (`app/.env`) & Create Secret
```env
DB_USER=kirana
DB_PASSWORD=kiranapass
DB_NAME=kirana_db
DB_HOST=host.docker.internal
REDIS_HOST=host.docker.internal
GEMINI_API_KEY=your_gemini_api_key
```
```bash
kubectl create secret generic kirana-env --from-env-file=app/.env
```

### 3. Build, Import, and Deploy
```bash
docker build -t kirana-ai:v0.7.0 ./app
docker save kirana-ai:v0.7.0 | docker exec -i desktop-control-plane ctr -n k8s.io images import -
kubectl apply -f k8s/kirana-deployment.yaml
kubectl get pods -w
```

### 4. Forward Port & Test
```bash
# Terminal 1
kubectl port-forward svc/kirana-ai-service 8000:8000

# Terminal 2 — Cold miss (seeds exact + semantic cache)
curl -s "http://127.0.0.1:8000/ask?q=I+want+2+Maggi+and+1+Tata+Salt,+what+is+the+total?" | python3 -m json.tool

# Repeat for exact cache hit (~2.8 ms)
curl -s "http://127.0.0.1:8000/ask?q=I+want+2+Maggi+and+1+Tata+Salt,+what+is+the+total?" | python3 -m json.tool
```