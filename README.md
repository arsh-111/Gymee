# Gym management system

Replaces a gym's paper ledger and gives everyone a free training account. One API
(FastAPI, PostgreSQL) and one installable web app (Next.js) serve the owner, front desk,
trainers, members, personal accounts, the entrance device and the platform administrator.
The same screens are also built into an Android app.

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

## Sample sign-ins (after `make seed`)

Messages are not really sent in development. Sign-in codes and links appear at
http://localhost:3000/dev/inbox.

| Who | Mobile | Sign in with |
| --- | --- | --- |
| Platform administrator | 9800000001 | Code |
| Owner, Iron House Gym (setup finished, sample members) | 9800000002 | Password `owner-pass-1`, then a code on a new browser |
| Front desk, Iron House Gym | 9800000003 | Password `desk-pass-1`, then a code on a new browser |
| Member, Iron House Gym (Rohan Mehta, has a trainer) | 9800000004 | Code |
| Owner, Strong Gym (setup not finished) | 9800000010 | Password `owner-pass-2`, then a code |
| Exercise reviewer (approves the library at `/review`) | 9800000011 | Code |
| Personal account, no gym (Neha Joshi) | 9800000012 | Code |
| Trainer, Iron House Gym (Arjun Patil, trains Rohan) | 9800000013 | Code |

These are sample values for development only. The entrance device is set up from the
owner's Settings → Devices and then opened on any browser at the link it gives.

## The Android app

```bash
make up && make migrate && make seed
make app                               # needs JDK 21 and the Android SDK
```

This makes `apps/android/app/build/outputs/apk/debug/app-debug.apk`, which signs in with the
people above. Putting it on a phone, turning on notifications and publishing it are in
`docs/runbooks/android-app.md`.

## What is fake in development

Outside services sit behind an interface, and development and tests use a fake:

| Service | In development | In production (see `docs/runbooks/deploy.md`) |
| --- | --- | --- |
| WhatsApp | Messages go to `/dev/inbox` | Meta WhatsApp Cloud API, approved templates |
| SMS fallback | Messages go to `/dev/inbox` | An Indian SMS provider with DLT templates |
| Notifications on phones | Shown in `/dev/inbox` beside the message they go with | Google Firebase, or off (`PUSH_PROVIDER`) |
| Payments | A test checkout at `/dev/pay/...` that sends signed webhooks | Razorpay (payment links, UPI AutoPay) |
| File storage | A local folder in the `api-data` volume | S3-compatible object storage |

Release 2 features are behind switches (`FEATURE_ONLINE_PAYMENTS`, `FEATURE_AUTOPAY`,
`FEATURE_SMS_FALLBACK`, `FEATURE_TRAINER_FEES`, `FEATURE_DIET_PLANS`, `FEATURE_RFID`).
`compose.yaml` turns them all on for development; the code keeps them off unless set.

## Commands

| Command | Does |
| --- | --- |
| `make up` / `make down` | Start or stop everything locally. `make up` rebuilds images, so run it after changing code |
| `make check` | Formatting, lint, types and all fast tests. Must pass before every commit |
| `make test-api` / `make test-web` | One test group (`make test-api args="-k payment"`) |
| `make test-e2e` | The browser tests at 390 px and 1280 px. Needs `make up`, `make migrate`, `make seed` and once `npx --prefix apps/web playwright install chromium`. About 30 minutes |
| `make migrate` / `make migration name="add plan version"` | Apply or create a database change |
| `make seed` | Sample gym, people and exercises. Development only |
| `make client` | Regenerate the TypeScript client from the API after changing an endpoint |
| `make app` | The Android app for testing. `make app task=bundleRelease` makes the file for Google Play |
| `make app-files` | Only the screens the app carries, as plain files in `apps/web/out` |
| `make format` | Fix formatting in both apps |
| `make logs` | Follow the containers' logs |
| `make load-test` | 100 gyms, 50,000 members, 20 check-ins a second, in its own database |
| `make backup` / `make restore-test` | Copy the local database / prove a backup restores |

## Where things are

```text
apps/api/            FastAPI app: app/modules/<area>/ router → service → repository, rules.py
  migrations/        Alembic, raw SQL with row-level security; tested down and up by every test run
  tests/             unit, integration, isolation (every endpoint, two gyms)
apps/web/            Next.js app: src/app holds routes only, src/features/<area> holds the work
  src/messages/      All text on screen (en.json)
  tests/             unit (vitest) and e2e (Playwright)
apps/android/        The Android app: shows the web app's screens from files on the phone
packages/api-client/ TypeScript types generated from the API (never edit by hand)
infra/               Dockerfiles, PostgreSQL scripts, load test
docs/                runbooks (deploy, Android app, alerts, restore, payments, lost device,
                     data breach), decisions, security review, Release 1 acceptance list,
                     and compliance.md: the Indian and US rules and what answers each
```

Rules every change must keep are in `CLAUDE.md`: gyms never see each other's data
(row-level security plus a test per endpoint), the server decides, money is whole paise,
repeats change nothing, and no secrets in the repository.

## Troubleshooting

- **A screen does not show your change**: the web app runs from a built image; run `make up`.
- **"relation ... does not exist"**: the database is behind; run `make migrate`.
- **Windows blocks Python tools**: they already run in the `api-dev` container
  (`docs/decisions/0001-run-api-tools-in-docker.md`).
- **Too many sign-in codes**: limits are per number and per network address. Wait 15 minutes,
  or in development clear them:
  `docker compose exec -T db psql -U postgres -d gymee -c "TRUNCATE rate_limit_hits"`.
