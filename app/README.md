
## Benchmark Progression (200 Concurrent Users)

| Version | Setup | Time | Split | Redis Hits | Postgres Hits | Failed |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **v0.2.1** | 1 server + Postgres + Pool + Semaphore | 1.447s | — | 0 | 187 | 13 (`ConnectionResetError`) |
| **v0.3.0** | 1 server + Redis Cache-Aside | 1.049s | — | 183 | 2 | 15 (`ConnectionResetError`) |
| **v0.4.0** | Nginx + 2 servers (`8001`/`8002`) + Redis | 0.957s | 100 / 100 | 195 | 5 | 0 |
