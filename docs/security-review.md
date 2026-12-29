# Security review: Release 1

Reviewed on 24 December 2026, before launch, as NFR-6 asks. The review covered the API, the web app, the entrance devices and the background jobs. It walked through the OWASP Top 10 (2025 edition) and the B11 checklist, and ran the dependency audits. Each "evidence" item is a test or a file that someone can run or read.

## Fixed during this review

| # | Problem | Risk | Fix and proof |
| --- | --- | --- | --- |
| 1 | The address-based request limits read the first `X-Forwarded-For` entry. The web app passes on whatever header the caller sends, so a caller could make up a new address for every request. | Anyone could get round the limits on code requests (which cost money per SMS or WhatsApp message) and on password tries. | Only the entry written by our own nearest proxy is believed, counted from the end (`FORWARDED_FOR_HOPS`). `client_ip` moved to `app/core/context.py`. Tests: `tests/unit/test_client_address.py`. |
| 2 | Password tries were limited per number only. | One machine could try one password against many numbers. | New limit per address. Both limits are now settings (`PASSWORD_TRIES_PER_NUMBER`, `PASSWORD_TRIES_PER_ADDRESS`). Test: `test_password_tries_are_limited_per_number_and_per_address`. |
| 3 | The web app sent no security headers and announced `X-Powered-By: Next.js`. | Framing (clickjacking), content-type sniffing, no second line of defence against injected scripts. | `apps/web/next.config.ts` now sends a content security policy, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy` (camera and location for our own pages only), `Cross-Origin-Opener-Policy` and HSTS. Every browser test now fails if a page breaks the policy (`tests/e2e/helpers.ts`). |
| 4 | The payments spreadsheet wrote names, references and reasons as typed. openpyxl turns text that starts with `=` into a live formula. | A member named `=HYPERLINK(...)` would run as a formula in the owner's spreadsheet. | Every cell is written as text. Test: `test_a_name_that_looks_like_a_formula_is_exported_as_plain_text`. |
| 5 | The ledger import read every row before checking the row limit. A 2 MB spreadsheet can unpack into billions of cells. | One upload could fill the server's memory for every gym. | Reading stops at 20,000 rows and 40 columns, and a larger file is refused, not cut short. Test: `test_a_spreadsheet_that_unpacks_into_huge_numbers_of_rows_is_refused_not_cut_short`. |
| 6 | Photos had no limit on picture size, only on file size. | A small file can unpack into a huge picture (a decompression bomb). | Pictures over 50 megapixels are refused before they are decoded. Tests: `tests/unit/test_photo_checks.py`, which also proves location data is removed. |
| 7 | API answers carried no caching rule. | A shared cache or CDN could keep someone's personal data. | Every API answer is `Cache-Control: no-store` with `nosniff`, unless the route sets its own rule (signed photo links do). Test: `test_a_photo_is_stored_without_its_hidden_data_and_opened_by_an_expiring_link`. |
| 8 | The API schema and its documentation pages were served in production. | Hands a map of every route to anyone. | Not served when `APP_ENV=production`. The web client is generated from the code, so nothing depends on the URL. |
| 9 | Password sign-in skipped the password hash for a number without an account, so those answers came back noticeably faster. | Anyone could find out which numbers have an account by timing the answers. | The hash now runs whether or not the account exists. Test: `test_an_unknown_number_costs_the_same_password_check_as_a_wrong_password`. |

## OWASP Top 10 (2025)

### A01 Broken access control

- The gym always comes from the signed-in role (`app/core/context.py`), never from the request.
- Every gym table has row-level security, and the app's database role cannot bypass it. Evidence: `tests/isolation/test_row_level_security.py`.
- Every endpoint has a declared access rule and is tried as another gym and as each wrong role. A new endpoint without a rule fails the build. Evidence: `tests/isolation/test_every_endpoint.py`.
- Health answers reach only the person and their accepted trainer. Evidence: `tests/integration/test_fitness_profile_and_privacy.py`.
- Files are private and served through signed links that expire; a changed signature gets 404. Evidence: `tests/integration/test_members.py`.
- Cross-site requests: cookies are `SameSite=Lax`, and every change made with cookies must carry a header that a form on another site cannot set (`app/main.py`).

### A02 Security misconfiguration

- Production refuses to start with a fake provider or a sample secret (`refuse_unsafe_production` in `app/core/settings.py`).
- Security headers and no schema in production: fixes 3 and 8.
- The development message inbox answers 404 in production.
- Session cookies are `HttpOnly`, `SameSite=Lax`, and `Secure` in production.
- Accepted: the content security policy allows inline scripts, because Next.js writes each page's data into inline scripts. A per-request nonce would remove this but makes every page dynamic. It still blocks scripts, connections and frames from any other site. Revisit if any page ever shows text that React does not escape.

### A03 Software supply chain failures

- Every dependency is pinned to an exact version, with `uv.lock` and `package-lock.json` committed. Each library was checked for upkeep and licence when it was added (see `update.md`).
- Audits on 24 December 2026:
  - `npm audit`: 0 vulnerabilities.
  - `pip-audit` on the API's locked packages: 1 finding. Pillow 13.0.0 has CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9): an integer divide in `ImageMath` can crash the process. No fixed release exists yet. It cannot be reached here, because the app never calls `ImageMath` (photos are only verified, resized and re-encoded). Upgrade Pillow when a fix ships.
- Recommended before launch: pin the base images (`python:3.12-slim`, `node:24-alpine`) by digest, turn on a dependency update bot, and run both audits in CI.

### A04 Cryptographic failures

- HTTPS only in production: TLS ends at the load balancer, the web app sends HSTS, and cookies are `Secure`.
- Passwords use Argon2id (`app/core/security.py`).
- One-time codes, refresh tokens, entrance device tokens and request-limit keys are stored only as keyed hashes, and compared in constant time.
- Background jobs that carry a mobile number, a code or an invitation link encrypt it with `FIELD_ENCRYPTION_KEY`.
- Location coordinates are never stored or logged. Error reports are checked not to contain them (`tests/integration/test_device_alerts_and_error_reports.py`).

### A05 Injection

- SQL: every query uses bound parameters through SQLAlchemy. A search found no SQL built from values in `apps/api/app`.
- HTML: React escapes all text. Nothing uses `dangerouslySetInnerHTML`. The content security policy is a second line.
- Spreadsheets: fix 4. Receipts are PDFs drawn as plain text cells.
- Messages go out as approved WhatsApp templates with parameters, never as free text.

### A06 Insecure design

- The server decides role, status and price; prices come from saved plan versions.
- Payments, scans and manual check-ins carry idempotency keys, so doing one twice changes nothing.
- Payments, audit entries and plan versions are append-only, enforced by the database: triggers refuse changes, and the app's role has no `UPDATE` or `DELETE` on them.
- Fees, limits and closing days are settings.
- Each entrance device has its own token and can be cancelled from Settings (`docs/runbooks/lost-device.md`).
- Under-18s need a parent's consent, and location check-in stays off for them.

### A07 Authentication failures

- One-time codes are hashed, last 5 minutes, lock after 5 wrong tries, and are limited per number and per address. Evidence: `test_codes_lock_after_five_wrong_tries`, `test_code_requests_are_limited_per_number`.
- Owners and front desk sign in with a password plus a one-time code on a new device. Password tries are limited (fix 2), and a number without an account takes as long to refuse as a wrong password (fix 9).
- Access tokens last 15 minutes. Refresh tokens rotate on every use, and reusing an old one ends every session of that person (`refresh_session`).

### A08 Software or data integrity failures

- WhatsApp webhooks are accepted only with a valid HMAC-SHA256 signature, compared in constant time, before anything is saved.
- Scan uploads from entrance devices are idempotent, so a retry after a dropped connection adds nothing.
- No scripts load from other sites, and the policy blocks any that try. Service workers come only from our own address.

### A09 Logging and alerting failures

- Request logs hold the method, path, status and time, never query strings or bodies.
- Logs hide mobile numbers, codes, tokens and coordinates (`app/core/logging.py`, `tests/unit/test_core.py`).
- Error tracking (`ERROR_TRACKING_DSN`) strips personal data before a report leaves the server (`app/core/monitoring.py`), tested with the real SDK.
- Alerts cover silent entrance devices, scans waiting, wrong device clocks and failed jobs (`docs/runbooks/alerts.md`).
- Money and permission changes go to the append-only audit log.
- Accepted: alerts are de-duplicated per process, so two workers can each raise the same alert once a day.

### A10 Mishandling of exceptional conditions

- Every error uses one shape. An unexpected error answers 500 with a plain message and the request id; details stay in the logs and the error tracker.
- A request's database changes roll back on any error. A request-limit try is saved in its own transaction, so failed tries still count.
- Jobs retry with a growing delay and then stop as failed, which raises an alert.
- Damaged photos and spreadsheets answer 422.

## B11 checklist

| B11 line | Status | Evidence |
| --- | --- | --- |
| Argon2id; codes hashed, 5 minutes, lock after 5 tries, limits per number and address | Met | A04 and A07 above; fix 1 |
| Short access tokens, rotating refresh tokens, secure same-site cookies, cross-site protection | Met | A01, A07 |
| Photos checked by content, resized, location removed, private, links expire | Met | Fix 6, A01 |
| Webhooks signed, saved first, processed once | Met | A08 |
| Logs hide mobiles, health answers, codes, tokens, coordinates | Met | A09 |
| Health answers only for the person and their accepted trainer | Met | A01 |
| Consent per purpose, with notice version and time | Met | `tests/integration/test_fitness_profile_and_privacy.py` |
| Under-18s: parent's consent, location check-in off | Met | A06 |
| Secrets from the environment only | Met | A02; `.env.example` holds sample values only |

## Before launch (for whoever deploys)

1. Serve the web app only over HTTPS. The load balancer in front of it must add the caller's address to `X-Forwarded-For`, which most do by default. With a CDN in front of the load balancer as well, set `FORWARDED_FOR_HOPS=2`.
2. Generate `SESSION_SECRET` and `FIELD_ENCRYPTION_KEY` as long random values and keep them in the hosting platform's secret store.
3. Set `ERROR_TRACKING_DSN` so errors and alerts reach someone.
4. Turn on dependency alerts and pin the base images (A03).
5. Before taking online payments (Release 2), consider an outside penetration test.

## Phase 12: online payments and SMS

| Risk | How it is handled | Test |
| --- | --- | --- |
| Forged payment confirmations | Webhooks are accepted only with Razorpay's HMAC-SHA256 signature of the raw body. With no secret configured, nothing is accepted. The fake gateway signs with a random key per process, so its webhooks cannot be sent from outside. | `test_a_repeated_or_replayed_gateway_webhook_records_one_payment_and_unsigned_ones_are_refused`, `test_only_a_body_signed_with_the_webhook_secret_is_accepted` |
| A replayed or repeated webhook paying twice | Saved first as a job keyed by the gateway's event id; each payment is recorded once by its gateway payment id (rule 4). | the same test |
| A payment counted from the member's screen | The return page only says "confirming". Money counts only from the signed webhook or the daily comparison, which reads the gateway's own records. | `test_a_member_pays_online_by_link_and_is_renewed_without_staff_action` |
| The member's money going to another gym's account | The gateway account belongs to one gym (`PAYMENTS_GYM_ID`); online payments are offered nowhere else. | `test_online_payments_are_offered_only_where_the_gateway_account_belongs` |
| An amount chosen by the caller | Links ask for what the server works out is due now; AutoPay takes only the fee the member approved. | `test_a_link_asks_only_for_what_is_due_now_never_a_renewal_months_ahead`, `test_a_new_fee_is_not_debited_until_the_member_approves_it` |
| A debit asked for twice after a crash | Each debit is claimed in its own transaction before the gateway is called, and never asked again; a lost answer ends in a payment link instead. | `test_autopay_pays_the_renewal_once_and_the_member_gets_no_reminder_meanwhile` |
| Member details in stored webhooks and SMS copies | Webhook bodies are stored encrypted. Message details for an SMS copy are encrypted and cleared once delivered, copied, or 24 hours old (`SMS_FALLBACK_HOURS`). Sign-in codes are never stored. | `test_a_message_whatsapp_refuses_goes_once_by_sms_and_its_details_are_then_cleared` |
| The test gateway in production | `/dev/gateway/*` answers 404 in production or with the real gateway, and production refuses the fake gateway while online payments are on. | `test_the_test_gateway_page_does_not_exist_in_production`, `test_production_refuses_fake_providers` |

## Phase 13: training fees, diet plans and RFID cards

- **Who may do what.** Only the trainer of an active engagement sets its fee, records or cancels a payment, and sends a diet plan. Only the owner sets a trainer's pay and sees collections. Members see only their own. Each endpoint has rows in `tests/isolation/test_every_endpoint.py`, including cross-gym cases.
- **Row-level security.** `trainer_payments` and `trainer_payment_voids` are limited by gym and are append-only (trigger plus `REVOKE UPDATE, DELETE`), so a mistake is cancelled, never edited. `diet_preferences` are read by a trainer only through `trainer_can_read(user, 'diet')`, so the member's sharing choice is enforced in the database. `diet_plans` are limited to the member and their trainer.
- **Money.** The server works out the amount as fee × periods. The client sends neither an amount nor a period. An idempotency key per attempt means a double tap records one payment, and a key reused for another engagement is refused.
- **UPI link.** It holds only the trainer's UPI ID, name and amount, and it is shown only where the trainer collects the fees. The QR code is drawn in the browser. No outside QR service is used.
- **RFID.** Only `sha256("R1." + number)` is stored. A card number is short (8–20 hex digits), so the hash can be reversed by brute force. That is acceptable because the number only opens the gym door, which the physical card already does. It is never shown again after linking. A card in use by another member is refused. Cancelling a card frees it, and leaving the gym cancels it.
- **Switches.** `FEATURE_TRAINER_FEES`, `FEATURE_DIET_PLANS` and `FEATURE_RFID` are checked on the server (409 `feature_off`), not only by hiding screens. The device list carries RFID hashes only while RFID is on.
- **Privacy.** Diet answers and plans are in the personal data download and are erased with training data.

## The Android app (28 December 2026)

The app is the website's own screens, carried on the phone and shown under the website's address (`docs/decisions/0003-android-app-from-the-web-screens.md`). "Phone" below means checked by hand on an Android 16 emulator; the rest are tests.

| Risk | How it is handled | Checked by |
| --- | --- | --- |
| A second way to sign in, weaker than the first | None was added. The app uses the same HTTP-only cookies as the website, so no script can read a session, and no other site may call the API. | Phone: of 527 requests for the API, none was for a screen, and no screen came from the network |
| Someone else's page shown inside the app, where it could pose as ours | Only the app's own files are shown. Any other address, such as the payment page, opens in the phone's browser. | Phone: payment, AutoPay and links |
| A session copied to another phone or a cloud backup | Backup and phone-to-phone transfer are switched off for everything the app keeps. | `AndroidManifest.xml`, `data_extraction_rules.xml` |
| A stolen session kept alive by the new repeat rule for lost answers | A repeat is accepted only with the same random key as the first try, which never leaves the phone except in that request. An old token without it still ends every session. | `test_renewing_again_after_a_lost_answer_is_not_a_stolen_token`, `test_an_old_token_without_the_phones_own_key_ends_every_session` |
| Another app reading receipts, downloads or photos | They sit in the app's own storage. One file at a time is lent to the app the person chooses. All are deleted at the next start and on signing in or out. | Phone: receipt, spreadsheet, camera |
| Another app sending ours a harmful link or notification | The `jymee:` link only brings the app to the front; nothing in it is read. A notification can open only one of our own screens. | Phone: links and notifications with other addresses are ignored |
| Private details on a locked phone | A notification has its own short wording, with no code or link. | `test_every_pop_up_can_be_written_from_its_message_and_shows_no_link_or_code` |
| Notifications reaching the wrong person or gym | The phone's address sits on the signed-in session: signing out ends it, and one phone notifies one person. A gym can look up only its own members' phones, by a database function. | `test_nothing_pops_up_on_a_phone_the_person_no_longer_uses`, `test_a_gym_cannot_reach_the_phones_of_another_gyms_member` |
| Google learning who uses the app | Google hears of a phone only after its owner turns notifications on there. The privacy notice says so. | Phone: nothing is sent before that |
| Someone picking up the unlocked phone | The optional lock covers the screens before they are drawn, and blocks touch, keyboard and screen reader until the phone's own check is passed. The server does not know about it, so it is privacy on the phone and not a second sign-in step. | Phone |
| Unencrypted traffic | Only the test build may use plain `http`. The build for the store refuses it. | `plainHttp` in `app/build.gradle` |
| A tampered build tool | Gradle's starter matches Gradle's published checksum, and the download is refused unless it does too. Every library in the app, with those the libraries bring in, is locked to an exact version. | `gradle-wrapper.properties`, `gradle.lockfile`, `package-lock.json` |

Accepted: the app does not detect rooted phones or check that it is an unmodified copy. Neither protects anyone but the phone's own user, because the server decides everything. The libraries that Android's own libraries bring in are not locked by checksum.

## A parent's consent, and records that go (29 December 2026)

| Risk | How it is handled | Checked by |
| --- | --- | --- |
| Someone makes up or changes a parent's link | The link carries what the child typed, encrypted and signed with `FIELD_ENCRYPTION_KEY`. A changed link is refused. It works for 72 hours; after a yes, it only takes that yes back. | `tests/integration/test_parents_consent.py` |
| The link's contents end up in a log | They stand after the `#`, which browsers do not send. The page sends them in the body of a request, and bodies are not logged. | `parents.py`; A09 above |
| A child agrees in place of the parent | The link goes to another number than the child's own, and only someone who enters an adult's birth date can agree. If that number has an account, the birth date of that account counts. | the same tests |
| A child types an adult's birth date, and the parent's yes makes it true | The link carries a birth date under 18: the account's own, when an adult's was typed. Once an account says under 18, typing another date does not end that. | `test_a_parents_yes_keeps_a_child_under_18_whatever_birth_date_the_child_typed` |
| Using the link to send messages to strangers | Five links a day to one number and five from one number. A request past the second limit does not count towards the first. The child's name in the message is cut to 40 characters, without digits, dots or slashes, so it cannot carry a link. | the same tests |
| The worker deletes more than it should | It may see and delete only sign-ins that have ended (row policy `sessions_ended`), and it can write nothing there. | `test_security_records_go_after_a_year_and_not_before` |
| The operator's commands reach someone's data | `export-person`, `erase-person` and `sign-out-person` run only on the server, with access to the API image. No web address does the same. | `app/admin.py` |

Accepted: this shows that an adult with that phone agreed, not that they are the parent. A lawyer has to say whether that is enough for India's rule 10, or whether a service such as DigiLocker is needed (question 3 in `docs/compliance.md`).
