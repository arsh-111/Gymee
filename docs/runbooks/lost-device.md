# An entrance device is lost, stolen or broken

An entrance device is the phone or tablet at the door that scans member codes. It signs in with its own token, never a person's password.

## Cancel it

1. The owner opens **Settings → Entrance devices**, finds the device and presses **Cancel device**.
2. The device's token stops working at once. Its next sync or upload is refused, it erases its saved member list, and its screen says it was cancelled.
3. The audit log records who cancelled it and when.

Cancelling cannot be undone. A device that turns up again is added as a new one.

## What is lost

- Scans still waiting on the device are lost if it never comes back online. **Settings → Entrance devices** shows how many were waiting at its last sync. Staff can check those members in by hand from the member's page.
- Nothing else: member cards and phone codes keep working on the new device, because codes are checked against the gym's member list, not the device.

## Add the new device

1. **Settings → Entrance devices → Add device**, then give it a name such as "Front door tablet".
2. On the new device, scan the QR code that appears, or open the link. It is shown only once, and anyone with it can check members in.
3. The device downloads the member list, then works offline as before.

## If the device was stolen

The saved list holds names, photos, statuses and code hashes. It holds no mobile numbers, payments, health answers or addresses (tested in `test_the_saved_list_holds_no_mobile_number_payment_health_answer_or_address`). Cancel the device at once: if it connects again, it erases the list. If the device is not locked and someone could read the names and photos, tell the gym. The gym decides, with the privacy notice, whether members must be told.
