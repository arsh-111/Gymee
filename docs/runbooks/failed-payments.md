# Runbook: a payment went wrong

For the gym owner and whoever supports them. Payments are never edited or deleted. A mistake is put right by voiding or refunding, and both keep the original payment with a reason and the name of the person who did it. Only the owner can void or refund.

This page covers payments taken at the desk and, where the gym takes them, online payment links and UPI AutoPay. Online money counts only when the gateway's signed message arrives, never because a member says they paid.

## Entered for the wrong member, or with the wrong amount

1. Open **Payments**, find the payment and choose **Void**. Give the reason, for example "Entered for the wrong member".
2. The payment stays in the list, marked Voided, and stops counting in the totals. If it paid for a renewal, that renewal is cancelled. If it paid for a first period, the member goes back to Pending payment.
3. The front desk records the payment again, correctly. A new receipt is sent.

A refunded payment cannot be voided, and a voided one cannot be refunded.

## The member paid twice, or paid more than they owed

The app flags these payments for the owner:

- **Flagged: already renewed**: the member had already paid for their next period. No extra period is added.
- **Flagged: paid more than owed**: the amount was more than the fee.

Decide with the member:

- Money taken by mistake: **Refund** the extra amount (say how it was given back and why), or **Void** the payment if the money never changed hands.
- The member wants it kept for later: refund it now and take it again when the next period is due. Counting it towards the next period automatically is not built yet.

## Money given back

Choose **Refund** on the payment, enter the amount (part or all), how it was returned and why. The membership dates do not change. To stop the member's time running while they are away, freeze the membership instead.

## The member says they got no receipt

1. Open **Messages** and look for the receipt to their number: sent, delivered or failed, with the reason.
2. If it failed, check the member's mobile number on their page.
3. The member can open every receipt in the app under **Fees**. Staff can open the receipt PDF from the member's payments and share it.
4. If receipts are failing for everyone, a background job is failing. See the `job … failed, attempt 8` row in `alerts.md`.

## The cash drawer does not match the app

1. The front desk sees **Collected today** on their home screen.
2. The owner opens **Payments**, chooses the day and compares by method (cash, UPI, card, bank transfer). Voided payments are listed but not counted.
3. For an accountant, **Download spreadsheet** gives any date range of up to a year.
4. A missing payment is recorded with the day it was paid, which cannot be in the future. A payment entered twice is voided.

## Online payments and AutoPay

Online payments show as **Online** in the payment list. "Recorded by" says **Payment link** or **UPI AutoPay**, and the reference is the gateway's payment id (`pay_...`), which you can search for in the Razorpay dashboard.

| What happened | What to do |
| --- | --- |
| The member paid by link, but the app still shows the fee as owed | Wait a minute and look again: the payment counts once the gateway's message is processed. The daily comparison also finds any payment whose message was lost and records it. If it is still missing the next day, find the `pay_...` id in the Razorpay dashboard and tell support. Do not record it again by hand: the comparison would then flag a duplicate. |
| The member paid by link and also in cash | The second payment is flagged for the owner. Refund one of them: refund cash in cash, or refund the online one in the Razorpay dashboard and then record the refund on the payment in the app with the same amount. |
| An AutoPay debit failed | Normal (Part A). The member gets a WhatsApp payment link at once, and the usual reminders start again. Nothing to do unless they ask. |
| The member paid cash while AutoPay was on | If the debit had not been asked for yet, it is skipped. If the bank already had it, the debit is flagged as already renewed: refund it in the Razorpay dashboard and record the refund in the app. |
| The fee changed and AutoPay stopped | AutoPay never takes a new amount without the member's approval. The member's Fees page asks them to approve the new amount; until they do, they get the usual reminders. |
| A member wants AutoPay stopped | They turn it off on their Fees page, or cancel it in their UPI app; leaving the gym also stops it. Staff cannot turn it off for them. |
| The alert `gateway payments for gym … are not in our records` | The gateway holds a payment this system does not know: someone used the Razorpay dashboard directly, or a link was made outside the app. Find the `pay_...` id in the alert, then record it at the desk with that id as the reference, or refund it. |

Razorpay takes a ₹1 approval payment when a member approves AutoPay. It is not a fee payment and is not recorded in the app. Check with Razorpay whether it is refunded automatically; if not, refund it from the dashboard.
