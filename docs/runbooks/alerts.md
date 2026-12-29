# Alerts and what to do

NFR-9. Alerts are error-level log lines that start with `alert:`. With `ERROR_TRACKING_DSN` set, they go to the error tracker (Sentry or self-hosted GlitchTip), which notifies the team. So do unhandled errors and jobs that have failed for good. Each alert is raised once a day per subject, not on every check.

Alerts and error reports never hold mobile numbers, codes, tokens, coordinates or health answers (`tests/integration/test_device_alerts_and_error_reports.py`).

| Alert or error | Meaning | What to do |
| --- | --- | --- |
| `entrance device … has not been heard from for N minutes while the gym is open` | No sync for 30 minutes (`DEVICE_SILENT_ALERT_MINUTES`) in opening hours. The device may be off, offline, or failing to upload. | Phone the gym. Ask whether the device screen is on and online. Scans are kept on the device and upload when it reconnects. If it is lost, follow `lost-device.md`. |
| `entrance device … last reported N scans waiting` | Scans have waited more than 24 hours (`DEVICE_WAITING_ALERT_HOURS`). | Ask the gym to open the entrance screen while online. If uploads still fail, look for errors from `/api/v1/sync/scans` in the error tracker. |
| `entrance device … has a clock N seconds out` | The device clock is more than 2 minutes off (`DEVICE_CLOCK_WARN_SECONDS`). Scans from the future are flagged, not counted. | Ask the gym to turn on automatic date and time on the device. |
| `job … failed, attempt 8` | A background job gave up after 8 tries, for example a receipt that WhatsApp kept refusing. | Read `last_error` on the job's `outbox` row. Fix the cause (an expired WhatsApp token, a template not approved), then set `failed_at = NULL, attempts = 0` on the row to run it again. Doing it again sends nothing twice. A sign-in code or a parent's link (`identity.send_message`) loses its details after three days: the person asks for a new one. |
| `N gateway payments for gym … are not in our records` | The daily comparison (`billing.compare_with_gateway`) found money at Razorpay that this system did not record. | Follow the last row of `failed-payments.md`. |
| `gateway payment … is for a link not in our records` | A paid link that the app has no record of, which should not happen. | Find the payment in the Razorpay dashboard, then record it at the desk with the `pay_...` id as the reference. |
| `payment messages are failing for gym …` | WhatsApp refused a payment message at sending. With SMS fallback on, the member gets an SMS within a minute. | Check the WhatsApp token and templates. If SMS also fails, check `SMS_TEMPLATE_IDS` and the DLT registration. |
| `phone notifications are failing` | Google refused a phone notification, or `FIREBASE_SERVICE_ACCOUNT` is wrong. WhatsApp messages are not affected. | Read the reason in the alert. Check that the key is valid and comes from the same Firebase project as the app's `google-services.json` (`android-app.md`). |
| `unhandled error` | An API request failed with a bug. | Read the stack trace in the error tracker, write a failing test, fix it. |

## Where the checks run

- Device checks: the worker task `attendance.watch_devices`, every 10 minutes.
- Job failures: the worker loop logs at error level when a job gives up (`app/worker.py`).
- Gateway comparison: the worker task `billing.compare_with_gateway`, daily. AutoPay debits: `billing.request_autopay_debits`, hourly. SMS fallback: `messages.send_sms_fallbacks`, every minute.
- Errors: the API and the worker both start error tracking when they start (`app/core/monitoring.py`).
