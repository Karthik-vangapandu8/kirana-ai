import json
import threading
from psycopg2 import pool
import redis

import config

# Shared Redis client
cache = redis.Redis(
    host=config.REDIS_HOST,
    port=config.REDIS_PORT,
    db=0,
    decode_responses=True,
)

# PostgreSQL Connection Pool + Semaphore
db_semaphore = threading.Semaphore(config.DB_MAX_CONN)
db_pool = pool.ThreadedConnectionPool(
    minconn=5,
    maxconn=config.DB_MAX_CONN,
    host=config.DB_HOST,
    port=config.DB_PORT,
    database=config.DB_NAME,
    user=config.DB_USER,
    password=config.DB_PASSWORD,
)


def fetch_products_with_cache() -> tuple[list[dict], str]:
    """Cache-aside helper for live inventory from Redis or PostgreSQL."""
    cached = cache.get("products_list")
    if cached:
        return json.loads(cached), "redis-cache"

    with db_semaphore:
        conn = db_pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, price FROM products ORDER BY id;")
                rows = cur.fetchall()
        finally:
            db_pool.putconn(conn)

    products = [{"id": r[0], "name": r[1], "price": float(r[2])} for r in rows]
    cache.set("products_list", json.dumps(products), ex=config.PRODUCTS_TTL_SECONDS)
    return products, "postgres-db"