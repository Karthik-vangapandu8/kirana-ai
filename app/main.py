import asyncio
import time
from fastapi import FastAPI, HTTPException, Query

import ai_cache
import config
from db import fetch_products_with_cache

app = FastAPI(title="Kirana AI Backend", version="0.6.0")


@app.get("/health")
def health():
    return {"status": "ok", "server_port": config.PORT, "version": "0.6.0"}


@app.get("/products")
def get_products():
    start = time.time()
    try:
        products, source = fetch_products_with_cache()
        return {
            "source": source,
            "server_port": config.PORT,
            "latency_ms": round((time.time() - start) * 1000, 2),
            "products": products,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/ask")
async def ask_assistant(q: str = Query(..., description="Customer shopping question")):
    start = time.time()
    normalized_q = q.strip().lower()

    # Tier 1: Exact Redis cache hit (~5 ms, 0 API calls)
    cached_answer = ai_cache.get_exact_cached_answer(normalized_q)
    if cached_answer:
        return {
            "question": q,
            "answer": cached_answer,
            "inventory_source": "redis-exact-cache",
            "server_port": config.PORT,
            "latency_ms": round((time.time() - start) * 1000, 2),
            "mode": config.LLM_MODEL,
        }

    # Tier 2: Semantic cache hit (match by meaning)
    query_vec = await asyncio.to_thread(ai_cache.get_embedding, normalized_q)
    semantic_answer, best_score = ai_cache.find_semantic_cached_answer(normalized_q, query_vec)
    if semantic_answer:
        return {
            "question": q,
            "answer": semantic_answer,
            "inventory_source": "redis-semantic-cache",
            "similarity": round(best_score, 4),
            "server_port": config.PORT,
            "latency_ms": round((time.time() - start) * 1000, 2),
            "mode": config.LLM_MODEL,
        }

    # Tier 3: Cold miss — ground with live inventory & call Gemini
    products, source = fetch_products_with_cache()
    answer = await asyncio.to_thread(ai_cache.generate_grounded_answer, q, products)
    ai_cache.save_to_caches(normalized_q, query_vec, answer)

    return {
        "question": q,
        "answer": answer,
        "inventory_source": source,
        "server_port": config.PORT,
        "latency_ms": round((time.time() - start) * 1000, 1),
        "mode": config.LLM_MODEL,
    }