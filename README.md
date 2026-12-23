# Gym management system

Replaces a gym's paper ledger and gives everyone a free training account. One API
(FastAPI, PostgreSQL) and one installable web app (Next.js) serve the owner, front desk,
trainers, members, personal accounts, the entrance device and the platform administrator.

## What you need

- Docker Desktop (or Docker Engine with Compose v2)
- Node.js 24 and npm
- GNU make, run from a POSIX shell. On Windows use Git Bash and install make with
  `winget install ezwinports.make`.

Python is not needed on your machine: the API and its checks run in containers.

## Run it

```bash
cp .env.example .env    # optional: every setting has a safe development default
npm ci                  # web dependencies, needed for `make check`
make up                 # database, API, worker and web; waits until healthy
make migrate            # create the tables
make seed               # sample gym, people and exercises (development only)
make check              # formatting, lint, types and all fast tests
```

Open http://localhost:3000. The API is at http://localhost:8000/api/v1 and its
description at http://localhost:8000/docs.

## Commands

| Command | Does |
| --- | --- |
| `make up` / `make down` | Start or stop everything locally |
| `make check` | Formatting, lint, types and all fast tests. Must pass before every commit |
| `make test-api` / `make test-web` / `make test-e2e` | One test group (`make test-api args="-k payment"`) |
| `make migrate` / `make migration name="add plan version"` | Apply or create a database change |
| `make seed` | Sample gym, people and exercises. Development only |
| `make client` | Regenerate the TypeScript client from the API |
| `make logs` | Follow the containers' logs |

## Where things are

See B2 in `projectguide.md` for the full layout, and `docs/decisions/` for choices that
differ from the suggestions there.
