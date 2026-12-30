# Incident 01: ConnectionResetError under 20 concurrent users
- **Cause:** Single-threaded HTTPServer with default queue size of 5.
- **Effect:** Overflowing customers got dropped (real-world equivalent of a 502 Bad Gateway).
- **Fix:** Add concurrency (multi-threading / Gunicorn workers) in upcoming chapters.
