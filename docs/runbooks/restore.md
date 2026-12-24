# Restore the database

NFR-4: daily backups plus the continuous database log. At most 15 minutes of data may be lost, the restore must finish within 4 hours, and a restore is tested every three months.

## Before you start

- Restore into a **new** database or server. Never restore over the live one: if the restore goes wrong, the live data is still there.
- Pause the worker so no reminders or receipts go out twice while you check (`docker compose stop worker`, or scale the worker to 0 on the host).
- Write down the time you are restoring to, and why, in the incident note.

## With a managed database (production)

The host keeps the daily backups and the log (point-in-time recovery).

1. In the host's console, restore to a new instance at the chosen time. Pick a time a few minutes **before** the problem.
2. On the new instance, create the two roles if the host did not copy them. Use `infra/postgres/init-roles.sh` with the real passwords: `gymee_owner` owns the tables, `gymee_app` is what the API uses.
3. Check the row counts of `gyms`, `members`, `payments` and `scans` against what you expect (see "Check" below).
4. Point `DATABASE_URL` and `DATABASE_MIGRATION_URL` at the new instance and redeploy the API, worker and web (`docs/runbooks/deploy.md`).
5. Start the worker again. It picks up queued jobs. Doing a job twice changes nothing (rule 4).

## From a dump file

`make backup` writes `backups/gymee-<time>.dump` locally. On a server, use the same `pg_dump --format=custom`.

```sh
# On the clean server, after init-roles.sh has created the roles:
createdb -U postgres -O gymee_owner gymee
pg_restore -U postgres --exit-on-error --dbname gymee gymee-<time>.dump
```

## Check

- Every table's row count matches the source. `make restore-test` does this comparison automatically.
- The app role can read: `SET ROLE gymee_app; SELECT count(*) FROM gyms;` returns 0 rows (row-level security, no gym chosen), not a permission error.
- Sign in as an owner. Check that the dashboard, the member list and today's payments look right.
- Entrance devices: they keep their scans while the server is away, so they upload them once it is back. Look at **Settings → Entrance devices** for scans waiting.

## Quarterly test

```sh
make restore-test            # the local database
make restore-test db=gymee_load   # after make load-test: 50,000 members
```

Record the date and the times it printed in `update.md`.
