# Release 1 acceptance tests: where each one is proved

Each line of "Acceptance tests for Release 1" in Part A of `projectguide.md`, with the automated test that proves it. API tests live in `apps/api/tests`, web unit tests in `apps/web/tests/unit`, and browser tests in `apps/web/tests/e2e`. Browser tests run on a 390 px phone and a 1280 px desktop.

Most lines have an API test named after the line. Browser tests walk through the main flows but are not one per line, which falls short of B13's "end to end, named after it". The entrance device lines are proved by unit tests of the device's own storage and sync code against a fake network, plus one browser test of the offline entrance screen.

Last updated 24 December 2026 (phase 11). Status: 38 of 39 automated. The animation line needs a person with a real phone.

## Members, money and messages

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 1 | The platform administrator registers a second gym with one command, and its owner logs in and completes setup without developer help | API `test_platform_admin_registers_a_second_gym_with_one_command`; browser "The platform administrator registers a second gym, and its owner signs in" and "A new gym's owner finishes setup and sets a fee, and a new member finishes their profile" |
| 2 | Staff add a member, take ₹2,500 in cash, and the member shows as Active with the end date three months later | API `test_staff_add_a_member_take_2500_in_cash_and_the_member_is_active_until_three_months_later`; browser "Staff add a member, take ₹2,500 in cash, and the member is Active with a receipt on WhatsApp"; keyboard only: "The front desk adds a member and takes ₹2,500 in cash with the keyboard alone" |
| 3 | The member receives a receipt on WhatsApp within one minute | API `test_the_member_receives_a_receipt_on_whatsapp_with_a_working_pdf`; the browser test of line 2 finds the message in the fake inbox within 15 seconds |
| 4 | The member completes their profile from the link, and the front desk cannot see any health answer | API `test_accepting_the_invitation_links_the_account_and_the_member_completes_their_profile`, `test_the_owner_and_front_desk_never_see_a_members_health_answers` |
| 5 | A valid QR code records one visit; scanning again 10 minutes later does not add another | API `test_a_valid_qr_code_records_one_visit_and_a_scan_ten_minutes_later_adds_none` |
| 6 | A screenshot of a QR code taken two minutes earlier is rejected | API `test_a_screenshot_of_a_qr_code_taken_two_minutes_earlier_is_rejected`; web unit "a screenshot taken two minutes earlier is rejected and not recorded"; browser "A member's phone code is accepted at the entrance, and the same code two minutes later is not" |
| 7 | With Wi-Fi off, 20 scans are stored, and all 20 appear once after reconnecting | Web unit "with Wi-Fi off, 20 scans are stored, and all 20 appear once after reconnecting"; API `test_uploading_the_same_scan_any_number_of_times_creates_one_record` |
| 8 | The day after an unpaid end date, the member shows as Expired, can still check in, and the visit is recorded | API `test_the_day_after_an_unpaid_end_date_the_member_is_expired_and_can_still_check_in` |
| 9 | An expired member with no visit for 30 days shows as Inactive and gets no more reminders | API `test_an_expired_member_with_no_visit_for_30_days_is_inactive_and_gets_no_more_reminders` (added in phase 11) |
| 10 | A member due in 7 days gets one reminder, and none after paying | API `test_a_member_due_in_7_days_gets_one_message_and_none_after_paying` |
| 11 | A front desk user cannot remove a member or see monthly revenue, even by calling the API directly | API `test_removing_hides_the_member_and_only_the_owner_can_restore`, `test_the_front_desk_sees_todays_collection_but_no_other_money_or_reports`, and `tests/isolation/test_every_endpoint.py` (every endpoint as each wrong role); browser "The front desk searches and filters members, but cannot remove one" and "The front desk sees the figures without the gym's revenue" |
| 12 | A user from gym A gets no data from gym B | API `test_one_gym_never_sees_another_gyms_rows`, `tests/isolation/test_every_endpoint.py` (every endpoint as another gym), `tests/isolation/test_row_level_security.py` |
| 13 | The owner imports 200 ledger entries and corrects the rows with errors | API `test_the_owner_imports_200_ledger_entries_and_corrects_the_rows_with_errors` (added in phase 11); browser "The owner imports ledger entries and corrects the rows with errors" (2 rows, on screen) |
| 14 | A removed member gets no messages, and the owner can restore them with history intact | API `test_removed_and_frozen_members_get_no_reminders`, `test_a_removed_member_cannot_be_charged`, `test_the_owner_restores_a_removed_member_with_their_payments_and_visits_intact` (added in phase 11) |
| 15 | A backup is restored to a clean server within 4 hours | `make restore-test`: dumps the database, restores it into a new empty database, compares every table's row count and checks row-level security. 690,350 rows restored in 9 seconds on the load-test data. Steps for the real server: `docs/runbooks/restore.md`. Not yet done on a separate machine |

## Entrance device

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 16 | With 500 members saved and the internet off, the device shows the right name, photo and status for 50 different members | Web unit "With 500 members saved and the internet off, shows the right name, photo and status for 50 different members"; browser "The owner adds an entrance device; it checks a printed card online and offline, then is cancelled" |
| 17 | The internet is cut halfway through an upload of 300 scans. After it returns, the server holds exactly 300 | API `test_the_internet_is_cut_halfway_through_an_upload_of_300_scans_and_the_server_holds_exactly_300`; web unit "the internet is cut halfway through an upload of 300 scans; after it returns the server holds exactly 300" |
| 18 | Two offline devices scan the same member 5 minutes apart. After both sync, the member has one visit | API `test_two_offline_devices_scan_the_same_member_five_minutes_apart_and_the_member_has_one_visit` |
| 19 | The device restarts with 100 scans waiting, and all 100 upload | Web unit "the device restarts with 100 scans waiting, and all 100 upload"; browser test of line 16 restarts the device offline from the service worker |
| 20 | A member pays while the device is offline. After syncing, both the device and the server show Active | API `test_a_member_pays_while_the_device_is_offline_and_after_syncing_both_show_active` |

## Plans and fees

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 21 | The owner sets a fee for the 6-month plan. Within one minute the front desk and members can see it, and no one deployed anything | API `test_a_price_change_applies_to_new_periods_only_and_is_listed_in_history`; browser "A new gym's owner finishes setup and sets a fee, and a new member finishes their profile" (screens read the fee again every 30 seconds) |
| 22 | The owner raises the 3-month fee. A current member's paid period and past receipts stay the same, and their next renewal shows the new fee | API `test_raising_a_fee_keeps_paid_periods_and_receipts_and_the_next_renewal_uses_the_new_fee` |
| 23 | A front desk user cannot change a fee, even by calling the API directly | API `test_front_desk_can_read_but_not_change_settings_or_plans`, `tests/isolation/test_every_endpoint.py` |
| 24 | A member who comes every day from Monday to Saturday shows a productivity rate of 100% | API `test_a_member_who_comes_every_day_from_monday_to_saturday_shows_a_productivity_rate_of_100_percent` |

## Location check-in

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 25 | A member opens the web app inside the gym and is checked in within 10 seconds, without tapping anything else | API `test_a_member_who_opens_the_app_at_the_gym_is_checked_in_without_another_tap`; browser "A member opens the app at the gym and is checked in, then undoes it" (the confirmation must appear within 5 seconds) |
| 26 | The same member opens the app 500 metres away, and no visit is recorded | API `test_the_same_member_opens_the_app_500_metres_away_and_no_visit_is_recorded` |
| 27 | A member who refuses location can still use the app and check in by QR code | API `test_a_member_who_refuses_location_can_still_use_the_app_and_be_checked_in_by_the_desk`; browser "A member who says no to location can use the app and is checked in by the front desk" and, for the QR code, "A member's phone code is accepted at the entrance, and the same code two minutes later is not" |
| 28 | Opening the app on a Sunday records no visit | API `test_opening_the_app_on_a_sunday_records_no_visit` |
| 29 | After a location check-in, no coordinates are found in the database or logs | API `test_after_a_location_check_in_no_coordinates_are_found_in_the_database_or_logs`; error reports too: `test_device_alerts_and_error_reports.py` |

## Joining a gym

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 30 | A person enters a valid gym code, the owner approves with a plan, and gym features appear in the person's app | API `test_a_person_enters_a_valid_gym_code_the_owner_approves_with_a_plan_and_gym_features_appear`; browser "A person joins by code and sees nothing of the gym until the owner approves" |
| 31 | Before approval, that person cannot check in or see any gym data, even by calling the API directly | API `test_before_approval_that_person_cannot_check_in_or_see_any_gym_data` |
| 32 | The owner replaces the code, and the old one is refused | API `test_the_owner_replaces_the_code_and_the_old_one_is_refused` |
| 33 | Staff add a mobile number that already has an account; after accepting, the person still has one account | API `test_staff_add_a_number_that_has_an_account_and_after_accepting_the_person_still_has_one_account` |
| 34 | A member leaves the gym and loses gym features, and the gym still has their past visits and payments | API `test_a_member_leaves_the_gym_and_loses_gym_features_and_the_gym_still_has_their_past_visits_and_payments` |

## Training

| # | Acceptance line | Proved by |
| --- | --- | --- |
| 35 | A person signs up without a gym, answers five questions, gets a weekly schedule and logs a workout, and is never asked to pay | API `test_sign_up_without_a_gym_and_one_account_per_number`, `test_a_suggested_schedule_follows_the_answers_and_avoids_the_injury`; browser "A new person gets a schedule, opens an exercise in 3D and logs a workout" |
| 36 | Every exercise in the library plays its animation on a low-cost Android phone without visible stutter | **Not automated.** All 71 movements play in the browser tests and on the contact sheet at `/dev/figures`, but nobody has watched them on a low-cost Android phone. Needs a person with one |
| 37 | A trainer assigns three exercises and one task; the trainee ticks them off, and the trainer sees the result | API `test_a_trainer_assigns_three_exercises_and_one_task_and_sees_what_the_trainee_ticked_off`; browser "Owner adds a trainer, who takes a trainee, assigns a plan and sees it ticked off" |
| 38 | A trainer cannot assign anything to a member who has not accepted them | API `test_a_trainer_sees_only_names_until_the_member_accepts` (an assignment before acceptance gets 404) |
| 39 | An exercise without trainer approval does not appear to users | API `test_exercises_stay_hidden_until_a_trainer_approves_them` |
