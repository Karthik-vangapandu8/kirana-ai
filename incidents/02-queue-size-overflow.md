# Incident 02: ConnectionResetError even with ThreadingHTTPServer
- **Cause:** ThreadingHTTPServer still inherits default request_queue_size = 5.
- **Effect:** Burst of 20 simultaneous connections overflowed the OS listen queue before threads could accept them.
- **Fix:** Subclassed ThreadingHTTPServer with request_queue_size = 128. All 20 requests now complete in ~0.17s.
