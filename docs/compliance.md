# Rules jymee has to follow: India and the United States

Checked on 29 December 2026 by reading the laws and the authorities' own guidance (sources at the end) and comparing them with what the app does. This is a working record, **not legal advice**: a lawyer has to confirm it before jymee opens to the public.

**Done** means the app does it and a test or a file shows it. **Open** says what is missing and who has it.

## Still open before opening to the public

| Who | What |
| --- | --- |
| Owner | The company's registered name and address, the Grievance Officer's name, postal and email address, and the hosting company, for the privacy notice |
| Owner | Hosting in India, with logs kept for one year (`docs/runbooks/deploy.md`) |
| Owner | WhatsApp's approval of the messages `parent_consent` and `parent_agreed`, and of one for telling people about a breach |
| Owner | Written contracts with the companies that process data for jymee (hosting, Meta, MSG91, Razorpay, Google) |
| Lawyer | The questions under "For the lawyer" |

## India

### Digital Personal Data Protection Act 2023 and Rules 2025

Most duties start on 13 May 2027. jymee follows them already.

| Rule | What it asks | What jymee does |
| --- | --- | --- |
| Act s. 5, Rules r. 3: notice | A separate notice in plain words: which data, why, how to withdraw, how to use one's rights, how to complain | Done: `/privacy`, on the website and in the app, linked at the end of every screen and wherever someone agrees to it. **Open:** a choice of the 22 languages of the Eighth Schedule |
| Act s. 6: consent | Free, specific and by a clear action. Only for data that is needed. As easy to withdraw as to give | Done: the notice, health answers (allergies too), location, offers and cookies are asked separately, and no box is ticked beforehand. Each has a switch on the account page or under "Cookie settings". Staff cannot say yes to offers for a member |
| Act s. 9, Rules r. 10: under 18 | A parent's consent that can be verified. No tracking, behavioural monitoring or targeted advertising | Done: the parent gets a link on their own phone, confirms that they are an adult and agrees; the birth date on the parent's own jymee account outweighs the one they type. Before that, only a scrambled form of the two numbers is kept, to limit the messages. The same link takes the consent back and closes the account. No offers and no location check-in under 18. **Open:** whether this check is enough, and whether visits and training history count as monitoring |
| Act s. 8(5), Rules r. 6: security | Encryption, access control, logs, backups, contracts | Done: `docs/security-review.md`. **Open:** logs for one year and contracts |
| Act s. 8(6), Rules r. 7: breach | Tell each person and the Board at once, and the Board in full within 72 hours | Done: `docs/runbooks/data-breach.md` |
| Act s. 8(7), Rules r. 8: keeping | Erase what is no longer needed. Keep data and logs for at least one year for the authorities | Codes, request limits, finished jobs and ended sign-ins go after one year (`SECURITY_RECORD_DAYS`). **Open:** a deleted account is erased at once, which may be too early for rule 8(3) |
| Act s. 11 and 12: see, correct, erase | On request | Done: download, corrections and deletion on the account page. For someone who cannot sign in: `python -m app.admin export-person` and `erase-person` |
| Act s. 13, Rules r. 9 and 14: complaints | A named contact and an answer in reasonable time, 90 days at most | The notice promises one month. **Open:** the officer's name |
| Act s. 14: nominee | Someone who can act after death | Done in writing: "Write to us" |
| Act s. 16, Rules r. 15: other countries | Allowed unless the government forbids it | Done: the notice names each company |

### Other Indian rules

| Rule | What it asks | What jymee does |
| --- | --- | --- |
| Cookies | India has no cookie law. The ministry's guide for consent managers (June 2025, not binding) describes a choice on the first visit | Done: "Accept cookies" and "Reject cookies", the same size and look, on the first visit. Nothing optional is kept before a yes |
| IT (SPDI) Rules 2011, in force until the DPDP Act replaces them | A published policy, consent for health data, a Grievance Officer who answers within one month | Done, except the officer's name |
| IT (Intermediary) Rules 2021, amended February 2026 | For companies that store or pass on what others write: a published user agreement, and complaints settled within 7 days | **Open:** whether jymee counts as one, because it stores the gyms' records. If so, it needs terms of use, and the notice must promise 7 days instead of one month |
| CERT-In directions 2022 | Report incidents within 6 hours. Keep logs for 180 days in India. A named contact. Correct clocks | `docs/runbooks/data-breach.md`. **Open:** hosting and the contact's name |
| Dark Patterns Guidelines 2023 | 13 kinds of design that push or trick people are forbidden | Done: checked one by one below |
| E-Commerce Rules 2020, and the 2026 amendment from 1 January 2027 | The company's name, address and Grievance Officer on the site. A complaint confirmed within 48 hours and settled within one month. A yearly check for dark patterns, with a certificate on the site | The notice promises both times. **Open:** whether these rules cover jymee; if they do, the certificate |
| RBI E-mandate Framework, April 2026 | The bank tells the customer 24 hours before a debit, and the customer can stop it at any time | Done: Razorpay sends the notice, the debit is asked for 3 days ahead (`AUTOPAY_DEBIT_DAYS_BEFORE`), and the member turns AutoPay off on the fees page |
| Persons with Disabilities Rules, amended 2023 | Digital products follow the standard IS 17802 | Every screen is tested against WCAG 2.1 AA (`apps/web/tests/e2e/accessibility.spec.ts`). **Open:** a check against IS 17802 itself |

## United States

jymee serves gyms in India, and only Indian mobile numbers can open an account. People in the US therefore mostly see the public pages, and most US laws do not reach jymee. It follows their main rules all the same.

| Rule | What it asks | What jymee does |
| --- | --- | --- |
| Cookies | No federal cookie law. California asks for equal choices: a "no" as easy to see and use as the "yes", and no new question for 12 months after a "no" | Done: equal buttons (`cookie-choice.spec.ts` compares them), and the question returns after one year |
| California CCPA and CPRA | For companies with more than $26,625,000 in yearly revenue ($28,488,750 from 1 January 2027), data on 100,000 people in California, or half their revenue from selling data | Does not apply today. The notice still gives the rights to know, delete and correct, says that nothing is sold or shared, and can be printed |
| California CalOPPA, no size limit | A privacy policy that is easy to find, with its date, the data, who receives it, and how "Do Not Track" is treated | Done: "Privacy notice" at the end of every screen; the notice has a part for the United States |
| COPPA: children under 13 | No data without a parent's verified consent | Done: nobody under 13 gets an account (`MIN_ACCOUNT_AGE`). The form asks for the birth date without saying why, keeps nothing when it is refused, and stays closed in that browser tab |
| FTC Act s. 5 | Say only what is true | The notice was written from the code. A change to one changes the other (`projectguide.md` B11) |
| FTC Health Breach Notification Rule | Tell people and the FTC within 60 days | Done: `docs/runbooks/data-breach.md` |
| Washington My Health My Data Act | Separate consent for health data, and no selling, for companies that aim at people in Washington | Not aimed at them. Health answers have their own consent all the same |
| Disabilities Act (ADA), Title III | No fixed standard for private websites. Courts look at WCAG 2.1 AA | The same tests as above |

## Dark patterns, checked one by one

| Pattern | In jymee |
| --- | --- |
| False urgency | None. A reminder gives the real date |
| Basket sneaking | None. The server works out what is due, and nothing is added |
| Confirm shaming | None. A "no" is as plain as the yes: "Reject cookies", "I do not agree", "Not now" |
| Forced action | None. Offers, health answers, location, notifications and optional cookies can all be refused |
| Subscription trap | None. AutoPay, a gym membership and the account each end from the member's own screens |
| Interface interference | None. Wherever a yes gives consent, the no looks the same: cookies, a parent, location, a trainer's request |
| Bait and switch | None. A paid period keeps its price, and AutoPay takes a new fee only after the member approves it |
| Drip pricing | None. The full amount stands on the pay button, tax included |
| Disguised advertisement | None. jymee has no advertisements |
| Nagging | None. Cookies are asked about once a year; hints that were closed stay closed |
| Trick question | None. No double negatives, and no box is ticked beforehand |
| Recurring billing | None hidden. The amount is shown before approval, and the bank tells the member before each debit |
| Rogue malware | None |

Check this table again every year and whenever a screen asks for money or consent.

## For the lawyer

1. Who is responsible for what: the gym or jymee?
2. Is a deleted account erased too early for DPDP rule 8(3), which asks to keep data for at least one year?
3. Is a parent's own phone, their word that they are an adult and their stored birth date enough for rule 10, or is DigiLocker needed? May one consent cover the health answers a child adds later?
4. Do gym visits and training history of 13 to 17 year olds count as tracking or monitoring under s. 9(3)?
5. Do the E-Commerce Rules or the Intermediary Rules cover jymee?
6. Terms of use are missing. Someone under 18 cannot make a contract in India.
7. The notice exists in English only.
8. What stays with a gym after an account is deleted: name and number, payments, visits, messages, call notes and the list of changes.

## Sources

- DPDP Act 2023: [notice](https://www.dpdpa.com/dpdpa2023/chapter-2/section5.html), [consent](https://www.dpdpa.com/dpdpa2023/chapter-2/section6.html), [duties](https://www.dpdpa.com/dpdpa2023/chapter-2/section8.html), [children](https://www.dpdpa.com/dpdpa2023/chapter-2/section9.html)
- DPDP Rules 2025: [start dates](https://www.dpdpa.com/dpdparules/rule1.html), [notice](https://www.dpdpa.com/dpdparules/rule3.html), [security](https://www.dpdpa.com/dpdparules/rule6.html), [breach](https://www.dpdpa.com/dpdparules/rule7.html), [keeping](https://www.dpdpa.com/dpdparules/rule8.html), [children](https://www.dpdpa.com/dpdparules/rule10.html), and the [order of October 2026](https://www.lexorbis.com/meity-clarifies-consent-and-audit-requirements-under-the-dpdp-act-through-the-removal-of-difficulties-order-2026-2/)
- [The ministry's guide for consent managers](https://www.pwc.in/research-insights/news_alert/regulatory-insights/business-requirement-document-for-consent-management-under-the-dpdp-act.html), [IT (SPDI) Rules 2011](https://prsindia.org/files/bills_acts/bills_parliament/2011/IT_Rules_2011.pdf), [changes to the Intermediary Rules](https://www.amsshardul.com/wp-content/uploads/2026/02/Legislative-Update-IT-Rules-Amendment.pdf), [CERT-In directions](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf)
- [Dark Patterns Guidelines](https://legal500.com/intelligence/india/consumer-protection/a-new-dawn-for-dark-patterns), [E-Commerce Rules 2020](https://taxguru.in/corporate-law/consumer-protection-e-commerce-rules-2020.html), [their 2026 amendment](https://taxguru.in/corporate-law/consumer-protection-commerce-amendment-rules-2026.html), [RBI E-mandate Framework](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13374), [accessibility rules of 2023](https://www.scconline.com/blog/post/2023/05/12/ministry-of-social-justice-and-empowerment-notified-rights-of-persons-with-disabilities-amendment-rules-2023-legal-news/)
- California: [CCPA regulations](https://cppa.ca.gov/regulations/pdf/ccpa_regs_coic.pdf) (sections 7004, 7011, 7013, 7025), [who it covers](https://cppa.ca.gov/faq.html), [amounts](https://cppa.ca.gov/regulations/cpi_adjustment.html), [CalOPPA](https://california.public.law/codes/business_and_professions_code_section_22575)
- [COPPA questions](https://www.ftc.gov/business-guidance/resources/complying-coppa-frequently-asked-questions), [FTC Health Breach Notification Rule](https://www.ftc.gov/business-guidance/resources/complying-ftcs-health-breach-notification-rule-0), [Washington My Health My Data Act](https://app.leg.wa.gov/RCW/default.aspx?cite=19.373&full=true), [ADA and websites](https://www.americanbar.org/content/aba-cms-dotorg/en/groups/business_law/resources/business-law-today/2025-august/digital-accessibility-under-title-iii-ada)
