import asyncio
import json
import os
import threading
import time
import psycopg2
from psycopg2 import pool
import redis
from dotenv import load_dotenv
from fastapi import FastAPI, Query
from google import genai

load_dotenv()

app = FastAPI(title="kirana-ai", version="0.5.0")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "kirana_db",
    "user": "kirana",
    "password": "kiranapass",
}

db_pool = pool.ThreadedConnectionPool(minconn=5, maxconn=20, **DB_CONFIG)
pool_semaphore = threading.Semaphore(20)
cache = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True)
PORT = int(os.getenv("PORT", "8000"))


def init_db():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            price INTEGER NOT NULL
        )
    """)
    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO products (name, price) VALUES (%s, %s)",
            [
                ("Maggi Noodles", 14),
                ("Aashirvaad Atta 5kg", 240),
                ("Tata Salt 1kg", 28),
            ],
        )
    conn.commit()
    cur.close()
    conn.close()


init_db()


def fetch_products_with_cache():
    cached = cache.get("products_list")
    if cached:
        return json.loads(cached), "redis-cache"

    with pool_semaphore:
        conn = db_pool.getconn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id, name, price FROM products")
            rows = cur.fetchall()
            cur.close()
        finally:
            db_pool.putconn(conn)

    products = [{"id": r[0], "name": r[1], "price": r[2]} for r in rows]
    cache.set("products_list", json.dumps(products), ex=30)
    return products, "postgres-db"


@app.get("/")
@app.get("/products")
def get_products():
    products, source = fetch_products_with_cache()
    return {
        "store": "kirana-ai v5 (fastapi + redis + postgres)",
        "server_port": PORT,
        "source": source,
        "products": products,
    }


@app.get("/ask")
async def ask_assistant(q: str = Query(..., description="Customer shopping question")):
    start = time.time()

    # 1. Check Redis prompt cache first
    cache_key = f"ask_cache:{q.strip().lower()}"
    cached_answer = cache.get(cache_key)
    if cached_answer:
        return {
            "question": q,
            "answer": cached_answer,
            "inventory_source": "redis-prompt-cache",
            "server_port": PORT,
            "latency_ms": round((time.time() - start) * 1000, 2),
            "mode": "gemini-3.5-flash-lite",
        }

    # 2. Retrieval step (live inventory from Redis/Postgres)
    products, source = fetch_products_with_cache()
    catalog_text = "\n".join(
        f"- {p['name']}: Rs. {p['price']}" for p in products
    )

    # 3. Grounded prompt
    prompt = f"""You are a helpful kirana store assistant.
Answer the customer's question using ONLY the inventory and prices below.
If an item is not listed, say it is out of stock. Keep the answer concise (1-2 sentences).

Inventory:
{catalog_text}

Customer question: {q}"""

    # 4. Real LLM call (offloaded to thread so event loop stays responsive)
    def call_gemini():
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        return response.text

    answer = (await asyncio.to_thread(call_gemini)).strip()

    # 5. Store answer in Redis for 60 seconds
    cache.set(cache_key, answer, ex=60)
    latency_ms = round((time.time() - start) * 1000, 1)

    return {
        "question": q,
        "answer": answer,
        "inventory_source": source,
        "server_port": PORT,
        "latency_ms": latency_ms,
        "mode": "gemini-3.5-flash-lite",
    }