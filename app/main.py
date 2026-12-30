import sys
import redis
import json
import psycopg2
import threading
from psycopg2 import pool
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000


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


class KiranaHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Simulate the same heavy task as before
        total = sum(i * i for i in range(100_000))

        cached_products = cache.get("products_list")

        if cached_products:
            products = json.loads(cached_products)
            source = "redis-cache"
        else:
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
            source = "postgres-db"

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        response = {
            "store": "kirana-ai v4 (multi-server + redis + postgres)",
            "server_port": PORT,
            "source": source,
            "products": products,
            "check": total,
        }
        self.wfile.write(json.dumps(response).encode())


class KiranaServer(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    init_db()
    server = KiranaServer(("127.0.0.1", PORT), KiranaHandler)
    print(f"kirana-ai v4 running at http://127.0.0.1:{PORT} ...")
    server.serve_forever()