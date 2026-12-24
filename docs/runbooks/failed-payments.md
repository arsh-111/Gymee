# Runbook: a payment went wrong

For the gym owner and whoever supports them. Payments are never edited or deleted. A mistake is put right by voiding or refunding, and both keep the original payment with a reason and the name of the person who did it. Only the owner can void or refund.

This page covers payments taken at the desk (Release 1). Online payment links and AutoPay are added in phase 12.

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
