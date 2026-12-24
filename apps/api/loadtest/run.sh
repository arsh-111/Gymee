#!/bin/sh
# NFR-3 load test in its own database: `make load-test`. Development only.
# Sizes and rates can be changed: LOAD_GYMS, LOAD_MEMBERS, LOAD_WORKERS, LOAD_SECONDS, LOAD_CHECKINS.
set -eu
python -m loadtest.database
alembic upgrade head > /dev/null
python -m loadtest.generate --gyms "${LOAD_GYMS:-100}" --members "${LOAD_MEMBERS:-500}"
# Several processes, as in production (WEB_CONCURRENCY); the driver shares the machine.
uvicorn app.main:app --host 127.0.0.1 --port 8100 --workers "${LOAD_WORKERS:-4}" --log-level warning &
server=$!
trap 'kill $server' EXIT
python -m loadtest.run --seconds "${LOAD_SECONDS:-60}" --checkins "${LOAD_CHECKINS:-20}"
