# CLAUDE.md

Gym management system: replaces a gym's paper ledger and gives everyone a free training account. Web app first, one pilot gym, built to hold many.

## Read these first

- `update.md`: read at the start of **every** session. It says what is done, what is next and what is blocked.
- `projectguide.md`: the full specification. It is long, so read the table at its top and open only the sections for the task. Go back to it whenever a rule, screen or name is unclear. Never guess a business rule.
- `docs/design/png/`: look at the matching mockup before building a screen.

Order of authority: the user's message, Part A of `projectguide.md`, Part B, mockups, existing code. Record any conflict in `update.md`.

## Commands

Created in phase 0. Keep this list true. Run make from a POSIX shell (Git Bash on Windows).

| Command | Does |
| --- | --- |
| `make up` / `make down` | Start or stop everything locally |
| `make check` | Formatting, lint, types and all fast tests, including the 3D player package. Must pass before every commit |
| `make test-api` / `make test-web` / `make test-e2e` | One test group |
| `make migrate` / `make migration name="add plan version"` | Apply or create a database change |
| `make seed` | Sample gym, people and exercises. Development only |
| `make client` | Regenerate the TypeScript client from the API |
| `make app` | The Android app for testing (needs JDK 21 and the Android SDK; `docs/runbooks/android-app.md`) |
| `make app-files` | The screens the app carries, as plain files in `apps/web/out` |
| `make figures` | Development only: export the exercise library for the 3D viewing page and the player's tests |
| `make stills` | Development only: render each exercise's still picture into `apps/web/public/exercise-stills` (shown at `/dev/figures`) and the home page's loop into `exercise-loops` |

## Rules that must never break

1. **Gyms never see each other's data.** Take the gym from the signed-in role, never from the request. Every gym table has row-level security, and every endpoint has an isolation test.
2. **The server decides.** Check role, status and price on the server, even if the button is hidden.
3. **Money is whole paise in integers.** No decimals. Payments, scans and audit entries are never edited or deleted.
4. **Doing it twice changes nothing.** This applies to payments, webhooks, scan uploads and jobs.
5. **Fees, plan lengths, closing days and limits are settings**, never numbers in the code.
6. **Location coordinates are never saved or logged.** Health answers are never shown to staff.
7. **Exercises stay hidden until a trainer approves them.**
8. **No secrets in the repository.** Outside services have a fake version, used in development and tests.
9. **Never claim something works unless you ran it.** Never skip or weaken a test to get a pass.

## Architecture

- `apps/api`: FastAPI, one application split into modules. `router` → `service` → `repository`. Pure calculations go in `rules.py`.
- A module may import another module's `service` only. Never its models, tables or repository.
- `apps/web`: Next.js and TypeScript. `src/app` holds routes only; the work lives in `src/features/<area>`. Features share code through `components/ui` and `lib`, not by importing each other.
- `apps/android`: the Android app. It carries the web screens as files and holds only what a page cannot do. `page.web.tsx` is a page only the website has, `page.app.tsx` only the app, `page.tsx` both.
- Old versions of the app stay on phones for months, so the API only adds. Do not remove or rename a path or a field that one of them still uses.
- API types come from `packages/api-client`, which is generated. Never write them by hand.
- Add an abstraction when a second real use appears, not before. The exception is outside services, which always sit behind an interface.

Full structure and module list: B2 and B3 in `projectguide.md`.

## Naming

| Thing | Style | Example |
| --- | --- | --- |
| Python files, functions, variables | `snake_case` | `calculate_renewal_period` |
| Python and TypeScript types, React components | `PascalCase` | `MembershipStatus`, `PlanCard` |
| TypeScript functions, variables | `camelCase` | `formatRupees` |
| Files and folders in `apps/web` | `kebab-case` | `plan-card.tsx`, `use-check-in.ts` |
| Tables | plural `snake_case` | `trainer_payments` |
| Columns | say the unit or kind | `price_paise`, `scanned_at`, `ends_on`, `is_active` |
| Settings | `UPPER_SNAKE_CASE` | `WHATSAPP_ACCESS_TOKEN` |
| Tests | say the behaviour | `test_expired_member_can_still_check_in` |

- Use the words in the specification: member, plan, membership, visit, scan, payment, engagement, assignment. One word per idea, everywhere.
- A name says what the thing is for. Avoid `data`, `info`, `helper`, `manager`, `utils2`, `temp` and unexplained short forms.
- Functions start with a verb. Yes/no values start with `is`, `has` or `can`.

## Code style

- One job per function and one subject per file. Split a function over about 40 lines or a file over about 300, if it makes reading easier.
- Full types everywhere: strict type checks in both languages. No `any` and no ignored type errors without a written reason.
- Handle errors where something useful can be done. Never swallow one silently. Use the shared error shape.
- Take the time from the shared clock so tests can control it. Never call "now" directly in a rule.
- Text on screen goes through the translation files. Colours and sizes come from design tokens.
- Before adding a library, check that it is maintained, that its licence fits, and that existing code cannot do the job. Look up its current usage with `context7`.

## Comments

- Explain **why**: the business reason, the limit, or the trap. Do not repeat what the code says.
- Put the requirement ID beside code that carries out a rule: `# ATT-3: scans within 4 hours are one visit.`
- Give every service function and shared component a short description of what it promises, what it changes, and the errors it can raise.
- Mark locks, retries, date arithmetic and security policies with a reason, because they look removable and are not.
- Update or delete a comment when the code changes. No commented-out code. A `TODO` needs an entry in `update.md`.

## How to work on each step

1. **Plan.** Read the requirement rows and the mockup. For a new module or a hard change, ask the `code-architect` agent (feature-dev) for a design and check it against `projectguide.md`.
2. **Test first** for rules, permissions, money, dates and sync.
3. **Build** the smallest complete slice: database, rules, API, screen.
4. **See it work.** Use Playwright to do the task as that role, at 390 px and 1280 px wide. Take a screenshot and compare it with the mockup.
5. **Review** with the plugins below. Fix every critical and important finding, or explain in `update.md` why not.
6. **Run `make check`.** Then update `update.md` and commit.

| Plugin | Use it |
| --- | --- |
| `feature-dev` | `code-explorer` and `code-architect` agents before a large change |
| `frontend-design` | Building screens. The mockups and tokens in B7 win over its own taste |
| `context7` | Current documentation for any library before using it |
| `playwright` | Steps 4 and the end-to-end checks |
| `security-guidance` | Runs by itself. Never ignore a warning; fix it or record why it does not apply |
| `pr-review-toolkit` | `/pr-review-toolkit:review-pr all` at the end of every phase, and `silent-failure-hunter` for payments and sync |
| `code-review` | `/code-review:code-review` when there is a GitHub pull request |

If a plugin is missing, say so in `update.md`, do the same check yourself, and carry on.

## Definition of done

- [ ] Meets each requirement ID it names, including the edge cases in Part A
- [ ] Permission and isolation tests cover every new endpoint
- [ ] Loading, empty, error and offline states work, and the screen matches the mockup
- [ ] Usable by keyboard, with labels and enough contrast
- [ ] Migration works forwards and backwards
- [ ] `make check` passes and review findings are dealt with
- [ ] `update.md` is current

## Keeping `update.md`

Update it in the **same commit** as the code. Change the status table, add one entry at the top of the change log, and record assumptions, blocked items and anything not tested. Write it for someone who has not seen the session.

If a change alters a rule or the structure, update `projectguide.md` too. Do not change Part A without the user's approval: put the proposal in `update.md`.

## Git

- One branch per phase: `phase-05-location-check-in`. Small commits such as `feat(attendance): record location check-in (ATT-15)`.
- Commit locally. Push, open a pull request, deploy or touch a live service only when the user asks.
- Ask before deleting data, rewriting history, or anything that costs money or messages a real person.
