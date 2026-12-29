# Deploy a new version

There are three services, built from two images:

| Service | Image | Command |
| --- | --- | --- |
| API | `infra/api.Dockerfile`, target `prod` | `uvicorn app.main:app` (the image's default) |
| Worker | the same API image | `python -m app.worker` |
| Web | `infra/web.Dockerfile` | the image's default (`node apps/web/server.js`, the standalone Next.js server), built with `API_INTERNAL_URL` pointing at the API and `NEXT_PUBLIC_SUPPORT_EMAIL`, the address people write to |

## Settings

- Set every setting in `.env.example` (B12) on the host, from its secret store. Production refuses to start with a `fake` provider or a sample secret.
- `WEB_CONCURRENCY` sets the number of API processes (uvicorn reads it). Start with 2 per CPU.
- Database connections: each API or worker process keeps up to 20 (a pool of 10, plus 10 more when busy). Keep processes × 20 under the database's connection limit, or put PgBouncer in front of the database.
- Run more than one worker only if needed. Jobs are taken with `SKIP LOCKED`, so two workers never run the same job.
- The API must be reachable only through the web app or the reverse proxy. It trusts `X-Forwarded-For` from private addresses only.
- **Privacy notice** (`/privacy`): before jymee opens to the public, search the `privacy` part of `apps/web/src/messages/en.json` for "will be added here" and fill in the company's name and address, the Grievance Officer and the hosting company. Have a lawyer check the text (`docs/compliance.md` lists the questions), remove the draft line, then change the date on the page and `NOTICE_VERSION` (`apps/api/app/modules/identity/rules.py`).
- **Where it runs, and logs**: host in India. Keep the logs of the API, the worker, the web app and the database for **one year**, in India, and take the time from a public time server (CERT-In asks for 180 days, the DPDP Rules for a year). Tell CERT-In who our contact person is. Why: `docs/compliance.md`.
- **Under 18** (`MIN_ACCOUNT_AGE`): get the WhatsApp templates `parent_consent` and `parent_agreed` approved first. Without them, nobody under 18 can open an account. The parent needs WhatsApp: the link is too long for an SMS, because Indian SMS templates allow [30 characters](https://docs.webengage.com/docs/trai-sms-dlt-regulations-india) for each part that changes. Have a message about a data breach approved too (`data-breach.md`).
- **Old records** (`SECURITY_RECORD_DAYS`): the worker deletes codes, request limits, finished jobs and ended sign-ins after this many days. Not below 365.
- **Online payments and AutoPay** (`FEATURE_ONLINE_PAYMENTS`, `FEATURE_AUTOPAY`): set `PAYMENTS_PROVIDER=razorpay`, the gym's own `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`, and `PAYMENTS_GYM_ID` (that gym's id). Online payments are offered only at that gym, so money always goes to the gym that earned it; each further gym needs its own account first. In the Razorpay dashboard, add a webhook to `https://<web host>/api/v1/webhooks/razorpay` (the web app passes `/api` through to the API unchanged) for the events `payment_link.paid`, `payment_link.expired`, `payment_link.cancelled`, `payment.authorized`, `payment.captured`, `payment.failed`, `token.confirmed`, `token.rejected`, `token.paused` and `token.cancelled`, and put its secret in `RAZORPAY_WEBHOOK_SECRET`.
- **Google sign-in** (AUTH-7): in Google Cloud console, set up the OAuth consent screen (app name, support email, scopes `openid`, `email`, `profile`), then create an OAuth client ID of type "Web application" with the authorised redirect URI `https://<web host>/api/v1/auth/google/callback` (the same host as `APP_BASE_URL`). Set `GOOGLE_SIGN_IN_PROVIDER=google`, `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Leave `GOOGLE_SIGN_IN_PROVIDER` unset (off) to hide the button. Production refuses `fake`.
- **Notifications on phones** (`PUSH_PROVIDER`): set it to `firebase` with `FIREBASE_SERVICE_ACCOUNT`, or leave it unset (off). `android-app.md` says where the key comes from. Production refuses `fake`.
- **SMS fallback** (`FEATURE_SMS_FALLBACK`): set `SMS_PROVIDER=msg91`, `SMS_API_KEY`, `SMS_SENDER_ID` and `SMS_TEMPLATE_IDS` (the DLT template id for each message template, as JSON). A template without an id is not sent by SMS.
- **Training fees, diet plans, RFID** (`FEATURE_TRAINER_FEES`, `FEATURE_DIET_PLANS`, `FEATURE_RFID`): no outside account is needed. First get the WhatsApp templates `trainer_fee_receipt`, `trainer_fee_reminder` and `diet_plan_added` approved by Meta. RFID needs a USB reader that types the card number like a keyboard, plugged into the entrance device. After turning RFID on, each device picks up the card hashes at its next sync.

## Steps

1. `make check` passes on the commit you deploy, and the browser suite (`make test-e2e`) passes.
2. Build and tag both images with the commit hash, and push them to the registry.
3. **Migrate first**: run `alembic upgrade head` once with the new API image, using `DATABASE_MIGRATION_URL` (the `gymee_owner` role). Migrations must work with the version still running: add columns and tables first, and remove old ones only in a later release. The same goes for the API's paths and fields, for much longer: old versions of the Android app keep calling them.
4. Roll out the API, then the worker, then the web app. Wait for `GET /api/v1/health` to return 200 on each API instance before moving on.
5. Smoke test: open the web app, sign in as an owner, and check that the home screen, the member list and an entrance device sync all work.

## When someone writes to us about their data

Confirm within 48 hours and answer within one month, as the notice promises. First make sure the request really comes from that person, or from the parent whose number is with a child's consent. If they can sign in, the account page does all of this. If not, run these with the API image:

| They want | Command |
| --- | --- |
| A copy of their data | `python -m app.admin export-person --mobile +91...` |
| Their account deleted | `python -m app.admin erase-person --mobile +91...` |
| To be signed out everywhere, after losing a phone | `python -m app.admin sign-out-person --mobile +91...` |

Note the request, the answer and both dates.

## Roll back

- **Code**: redeploy the previous image tag. The previous version still works with the new database, as long as step 3's rule was kept.
- **Database**: every migration has a tested downgrade (`alembic downgrade -1`). Use it only if the new version wrote nothing the old one cannot read. Otherwise fix forwards with a new migration.
- **Data loss or damage**: follow `restore.md`.

## After the deploy

Look at the error tracker for new errors in the first hour. Check that no `alert:` lines appear that were not there before (`alerts.md`).
