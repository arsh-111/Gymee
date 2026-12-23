# 2. Keep the job queue in PostgreSQL, not Redis

Part A suggests Redis with a worker. B3 also requires that a payment, its membership
change and its outgoing event be saved in one transaction through an `outbox` table.
With the outbox already in PostgreSQL, the worker reads it directly with
`FOR UPDATE SKIP LOCKED`, so a second queue would add a service without adding safety.

Revisit when jobs exceed a few hundred a second, or a job needs sub-second latency.
`REDIS_URL` stays in `.env.example`, unused, so the settings list matches B12.
