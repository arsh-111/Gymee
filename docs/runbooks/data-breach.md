# Personal data has leaked, or may have

A breach is any time personal data was seen, copied, changed, lost or locked by someone who should not have been able to. Act on a suspicion: the clocks below start when we **notice**, not when we are sure.

## Who must hear, and by when

| By when | Who | How | Rule |
| --- | --- | --- | --- |
| **6 hours** after we notice | CERT-In | incident@cert-in.org.in, or 1800-11-4949. Send the logs with it | CERT-In directions of 28 April 2022, point (ii) and Annexure I |
| **At once** | Every person whose data it is, in plain words | SMS or WhatsApp to their number, and a notice in the app | DPDP Rules 2025, rule 7(1) |
| **At once**, then the full report **within 72 hours** | Data Protection Board of India | The Board's website | DPDP Rules 2025, rule 7(2) |
| **At once** | The owner of each gym whose records are affected | Phone, then in writing | They are responsible for their own records |
| **60 days** at most | Only if people in the United States are affected: each person and the FTC, and the press if it is more than 500 people in one state | ftc.gov | FTC Health Breach Notification Rule. Each state also has its own law: ask the lawyer |

Rule 7 becomes law on 13 May 2027. Keep to it now: people need to know just as much.

## First hour

1. **Write down** the time we noticed, who noticed and how. Keep adding to this note: it becomes the report.
2. **Keep the evidence.** Take a copy of the database and save the logs of the API, the worker, the web app and the host **before** changing anything.
3. **Stop it**, with the smallest step that works:

| What leaked | Do this | What else it does |
| --- | --- | --- |
| One person's sign-in | `python -m app.admin sign-out-person --mobile +91...`. A gym's owner can do it for staff (**Settings → Staff**) | Nothing else |
| An entrance device | `lost-device.md` | Nothing else |
| `SESSION_SECRET` | Put a new one in the secret store and redeploy | Everyone signs in again. Codes, invitations and entrance devices stop working: add each device again |
| `FIELD_ENCRYPTION_KEY` | The same | Messages waiting in the queue are lost. Parents' links stop working, so a parent who wants to take back a consent writes to us |
| Database password | Change it for `gymee_app` and `gymee_owner`, then redeploy | A short interruption |
| WhatsApp, SMS, Razorpay, Google or Firebase key | Replace it in that company's console, then in the secret store. Tell the company | Messages or payments wait until then |
| We do not know | Take the web app offline until we do | Entrance devices keep working and upload later |

## Find out what happened

- `audit_entries` says who changed what, and when. The request logs hold the time, the path, the result and a request number, never personal data.
- List the people affected, the kinds of data (see the notice at `/privacy`) and the dates.
- **Health answers, payments, or people under 18 make it serious.** Say so in every report.

## What to tell each person

Short, in plain words, and only what we know (rule 7(1)):

> On **{date}** someone outside jymee could see **{which data}** in your account, because **{cause}**. This could mean **{what may happen, for example false messages that seem to come from your gym}**. We have **{what we did}**. Please **{what they should do, for example never share a code}**. Questions: **{name, phone, email}**.

There is no button for sending this. Take the numbers from the database and send it from the WhatsApp Manager or MSG91. WhatsApp only delivers approved templates, so have one approved before launch. For someone under 18, tell the parent whose number is with the consent.

## What to tell the Board

- **At once:** what happened, how much data and how many people, when, where, and the likely effect.
- **Within 72 hours:** the events and the cause, what we did to limit it, what we found out about who did it, what stops it from happening again, and how and when people were told.

## Afterwards

1. Write a test that fails because of the hole, then fix it.
2. Add the breach, the reports and the dates to `docs/security-review.md`.
3. Keep the logs and the note for at least one year.
