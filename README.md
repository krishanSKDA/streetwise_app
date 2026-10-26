# Streetwise

A city maintenance map for Colombo: citizens report problems, an AI triages each report under fixed rules, staff handle the hard cases, and the public watches the city get fixed.

Live: https://streetwise.krishan-dev.workers.dev

## Project layout

| Path | Job |
|---|---|
| `backend/` | The API: a **Python** Cloudflare Worker using D1 and Workers AI. It also serves the built frontend in production |
| `backend/src/main.py` | Worker entrypoint: converts the Workers request to a plain `ApiRequest` and back |
| `backend/src/streetwise/app.py` | Every route in one table, and the one place errors become JSON |
| `backend/src/streetwise/triage/` | Triage: request checks, prompt, model call, output checks, keyword fallback, routing rules |
| `backend/src/streetwise/cloudflare.py` | The only module that touches the JavaScript runtime (D1, Workers AI) |
| `backend/migrations/` | D1 schema and example data, applied in order |
| `backend/src/streetwise/reports/` | Citizen reports: form checks, photos, ids and follow tokens, statuses, follow timeline |
| `backend/src/streetwise/staff/` | Staff rules: passwords, sessions and the role check, queue reasons, duplicates, allowed status changes, input and settings checks |
| `backend/src/streetwise/routes/` | One module per area: public, reports, triage, auth, staff, admin, summary |
| `backend/src/streetwise/summary/` | The weekly summary: the facts it may use, and the checks every sentence must pass |
| `backend/src/streetwise/forecast.py` | The 7 day forecast and its backtest |
| `.github/workflows/deploy.yml` | Tests on every push; deploys `main` when they pass |
| `backend/scripts/` | `eval.py` (accuracy on the labelled reports), `smoke.py` (checks a running site), `create_user.py` (the first admin), `build_seed.py` (generated migration 0002) |
| `backend/tests/` | pytest. Routes run against SQLite built from the real migrations |
| `frontend/` | React + Vite app. In dev it proxies `/api` to the backend on port 8787 |
| `frontend/src/pages/` | `MapPage` (public map, list, report form, report card) and `FollowPage` (private status page) |
| `frontend/src/staff/` | The staff area at `/staff`: sign in, queue, review, reports, and for admins zones, settings, audit log and people. Loaded only when opened |
| `frontend/src/map/` | MapLibre map: clustered pins, zones, report pin placement; the small map on the review screen |

## API

| Route | Who | Purpose |
|---|---|---|
| `GET /api/config` | public | City name, map area, report types, sizes and counter names, from the settings table |
| `GET /api/zones` | public | The zones with their status, pause reason and date |
| `GET /api/stats` | public | Live totals: open, fixed in the last 30 days, fixed in total |
| `GET /api/stats/daily?zone=` | public | The 30 day chart: reports and fixes per day, for the city or one zone |
| `GET /api/stats/forecast` | public | Expected reports per zone for the next 7 days, with last week's error |
| `GET /api/summary/weekly` | public | The AI's weekly summary; every sentence carries the report ids it is based on |
| `GET /api/reports?type=&zone=&status=` | public | Open reports and reports fixed in the last 30 days. Never anything waiting for a person, no tokens, no private fields |
| `POST /api/reports` | public, 5 a minute per address | Create a report: checks, triage, routing; returns the id and the private follow link |
| `GET /api/reports/{id}/follow?token=` | link holder | The follow page: status and each step with its time. A wrong token and an unknown id get the same 404 |
| `GET /api/reports/{id}/photo` | public, or link holder | The photo, for public reports or with the follow token |
| `POST /api/triage` | marker, 200 a minute per address | The contract endpoint. Stores nothing |
| `POST /api/auth/signin` | anyone; 10 a minute per address, 5 per email | Email and password. Sets an HttpOnly session cookie |
| `POST /api/auth/signout`, `GET /api/auth/me` | signed in | End the session; who am I |
| `GET /api/staff/queue` | staff, admin | Reports that need a person, most urgent then oldest, with counts per reason |
| `GET /api/staff/reports/{id}` | staff, admin | Everything about one report: AI decision and reason, likely duplicates, history with names |
| `POST /api/staff/reports/{id}/approve` | staff, admin | Publish (optionally with type, size or priority changed); restores a rejected report |
| `POST /api/staff/reports/{id}/edit` | staff, admin | Change type, size or priority |
| `POST /api/staff/reports/{id}/reject` | staff, admin | Reject with a reason the citizen sees |
| `POST /api/staff/reports/{id}/merge` | staff, admin | Merge into another open report (`{"into": "SW-…"}`) |
| `POST /api/staff/reports/{id}/in-progress`, `/fixed` | staff, admin | Close the loop |
| `GET /api/admin/zones`, `POST /api/admin/zones/{id}` | admin | Zones with open counts; pause with reason and date, or resume |
| `GET /api/admin/settings`, `POST /api/admin/settings` | admin | Read and save settings, whole top-level keys at a time |
| `GET /api/admin/users`, `POST /api/admin/users`, `POST /api/admin/users/{id}` | admin | List, add, change role, remove or restore access, set a new password |
| `GET /api/admin/audit?actor=&report=` | admin | Who did what to which report or setting, newest first |

Staff reports use the public `GET /api/reports?zone=&status=&type=` for the "close the loop" list: it already returns exactly the published, in progress and recently fixed reports.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/), Node 22.12 or newer, and a free Cloudflare account (Workers AI has no local version, so dev calls the real model).

```sh
npm run install:all                 # backend: uv sync + wrangler; frontend: npm install
cd backend
npx wrangler login
npm run db:migrate:local            # schema + example data into a local D1
cd .. && npm run create-user -- you@example.com admin --local   # asks for a password
cd backend && npm run dev           # API on http://localhost:8787
# second terminal
cd frontend && npm run dev          # app on http://localhost:5173; staff area at /staff
```

There are no accounts in the migrations, so no password is ever in the repository. `create_user.py` asks for the password, hashes it with the same settings as the Worker, and sends only the hash to D1. After the first admin, people are added on the People screen.

## Tests

```sh
npm test                            # from the root; runs `uv run pytest` in backend/
```

No network or Cloudflare account needed. The tests cover the routing rules (including precedence), the fallback when the model fails, hangs, returns invalid output or is switched off, retries and the time budget, input checks, zone lookup, the contract schema, and the API end to end on SQLite with the real migrations: the citizen journey, what the public may and may not see, follow-link security and photos.

For the staff side: every `/api/staff` and `/api/admin` route is taken from the route table and called signed out (must be 401) and, for admin routes, as staff (must be 403), so a new route without a role check fails the tests. Also sign-in (same answer for a wrong password, an unknown email and a removed account; throttling per email and per address), session expiry, removed accounts losing access at once, the JSON-only rule for staff writes, every allowed and refused status change, the queue reasons and order, duplicates, merging, the audit log, and settings that take effect without a redeploy.

SQLite cannot show problems that only the Workers runtime has, so after a deploy run the read-only smoke check against the real site:

```sh
npm run smoke -- https://streetwise.krishan-dev.workers.dev
```

## Deploy from nothing

```sh
cd backend
npx wrangler login
npx wrangler d1 create streetwise   # copy the database_id into backend/wrangler.jsonc
npm run db:migrate:remote
cd .. && npm run create-user -- you@example.com admin --remote
npm run deploy                      # builds frontend/, deploys backend/ with it
```

The first deploy on a new account asks you to register a `workers.dev` subdomain in the Cloudflare dashboard (Workers & Pages).

## Triage

`POST /api/triage` follows the contract in `backend/contract/`. It stores no report.

1. **Rate limit.** 200 calls per minute per address, counted in D1 (addresses are stored hashed), so a marker's batch is not refused.
2. **Check the request.** Bad input gets a 400 with a list of what is wrong. `reported_at` accepts times with or without seconds, because the labelled data has none (`2026-10-22T19:04+05:30`). Unknown extra fields are ignored rather than rejected.
3. **Find the zone.** The zone the point falls in, or the nearest zone edge when the point is in a gap between zones or outside the city.
4. **Ask the model** (`@cf/google/gemma-4-26b-a4b-it` by default) for type, size, priority, confidence and reason as strict JSON. Each attempt has a 4.5 s timeout; one retry if at least 1.5 s of the 7.5 s budget remains.
5. **Check the model output.** Any value outside the allowed types, sizes, 1 to 5 or 0 to 1 means the output is not used. This is also the defence against prompt injection in report text.
6. **Fall back to keyword rules** when the model is off, fails, times out or gives invalid output. The result says `triaged_by: "rules"`.
7. **Route by fixed rules**, read from settings:
   1. a reject type (`not_relevant`) is rejected, even at high priority, so staff see it under "not relevant" and can restore it;
   2. priority 4 or more goes to a person;
   3. confidence under 0.7 goes to a person;
   4. everything else is published.

The model can be switched off, or swapped, in settings (`triage.model_enabled`, `triage.model`) without a redeploy.

## Accuracy

Measured with `npm run eval -- --url <base url>` (or `--rules`). Every 4th report is held out. Full history: `backend/eval/history.md`.

Final runs, live, Gemma 4 26B (two runs on 25 October UTC gave the same scores):

| Set | Type | Priority | Priority within 1 | Urgent (P4/P5) published without a person |
|---|---|---|---|---|
| All 40 | 98% (39/40) | 80% (32/40) | 95% (38/40) | 0 of 14 |
| Hold-out 10 | 100% (10/10) | 80% (8/10) | 90% (9/10) | 0 of 4 |

Priority varied between 75% and 80% across earlier runs at temperature 0. **Every priority miss is too high, never too low** (8 of 8). The model errs toward caution, so mistakes send a report to a person instead of hiding an urgent one.

Models compared on the same prompt (all 40): Llama 3.3 70B scored 100% type and 70% priority, but published one P4 hazard without a person and costs about 4 times as much. Llama 4 Scout scored 100% type, 70% priority and was the fastest. Gemma was chosen for the best priority accuracy and the lowest cost per call on the free allowance.

**Keyword rules alone** score 95% type and 92% priority on the 40, but that number is not honest: the keywords were written after reading all 40 reports, so they partly memorise them. Expect much lower on unseen reports. The rules exist so that no report is lost when the model is down, not to compete with it.

### Three reports it gets wrong

From the final run:

- **r-0135 "Bin lid broken at the bus stand"**: expected P1, got P4. The priority scale says a hazard at a bus stop is P4, and the model applies that to the place rather than the danger: a broken lid cannot hurt anyone. r-0101 ("Bags dumped behind the bus shelter", P2 → P4) is the same mistake. The prompt's guide explains the scale; it does not yet say "the place only matters if the thing is a hazard". I left the prompt alone rather than tune it to these two labelled reports.
- **r-0120 "Storm drain grate missing, water and a big open hole"**: expected flooding, got pothole (both P5). The only type miss. Both readings are defensible: the label files drain fittings under flooding, the model reads "open hole" as road damage. The priority, which decides the route, is right.
- **r-0128 "Pothole at the roundabout, motorbikes braking hard"**: expected P3, got P4. The model reads hard braking as a near accident, which the scale puts at P4. Over-cautious, and it only costs a person's review.

The model's confidence is almost always 0.8 to 1.0, so the confidence rule rarely sends anything to a person. High priority does that work instead.

### Response time

The model's time is capped by the budget: 4.5 s per attempt, one retry, 7.5 s in all, then the keyword rules. This was checked on the real runtime: with the timeout set to 0.5 s, each attempt stopped at 0.51 s and the report fell back to rules. In the final live runs the Worker's own wall time (from `wrangler tail`) peaked at 6.8 s, and the slowest call measured from my machine took 7.0 s. In one earlier run, four calls in a row took 10.5 to 15.5 s from my machine, although each was answered by the model inside the budget. That extra time was outside the Worker (the network or Cloudflare starting the Worker), so it cannot be fixed in code; it did not happen again.

## Bonus items

| Item | Built | How |
|---|---|---|
| Replay | Yes | "Replay the last 30 days" on the map: a time slider that plays day by day. A report is drawn on a day if it was received by then and not yet fixed. It uses the public list the map already has, so it makes no extra request |
| Weekly city summary | Yes | Under "This week, in short". See below |
| Forecast | Yes | Under "Last 30 days and next 7". See below |
| Live push | **No** | See below |
| Deploy from GitHub | Yes, once two secrets are added | See below |

**Weekly summary.** Every sentence links to the reports it is based on, and it says nothing the data does not contain. That is enforced in code, not left to the prompt:

1. The server computes the week's facts: counts, types, zones and priorities, each under a key, from public reports only. The model never sees a citizen's own words, so a report cannot slip instructions into the summary.
2. The model cites fact keys, not report ids. The server turns keys into the report ids behind them, so a link can only point to reports the facts contain.
3. Every sentence is checked: the keys must exist, and every number it writes must appear in the facts it cites (or in the week's dates). Failing sentences are dropped. If fewer than 2 survive, or the model is off or fails, plain rules write the summary from the same facts, and the page says so.
4. It is written by the first visit of the day and stored (`summaries`, migration 0007), so later visits cost no model call.

Limit: a number written as a word ("five") is not caught by the check. That is why the urgent total is its own fact: the model first wrote "Five urgent reports" by counting the 5 examples it was given, when the real total was 6.

**Forecast.** Expected reports per zone for the next 7 days: the average day of the last 21 complete days, times 7. To show how far to trust it, the same method predicts last week from the 3 weeks before it, and the page shows that forecast next to what really happened (for example "10.3 / 6"). It is a plain average, chosen because it is easy to check; with only 30 days of history a seasonal model would be guessing.

**Live push: not built.** The map polls every 10 seconds, which the brief accepts. Push on Cloudflare means a long-lived connection (server-sent events or a WebSocket). In a Python Worker on the free plan, a connection that checks D1 every few seconds keeps using CPU for as long as it is open, and sign-in alone already uses more than the stated 10 ms. The proper tool (Durable Objects with WebSocket hibernation) is a second service to run and test. I chose not to risk the must-haves for it.

**Deploy from GitHub.** `.github/workflows/deploy.yml` runs the backend tests and the frontend typecheck and build on every push and pull request. On `main`, only if they pass, it applies new migrations, deploys and runs the smoke check against the live site. To switch it on, add two repository secrets (Settings → Secrets and variables → Actions):

- `CLOUDFLARE_ACCOUNT_ID`: the account id from the Cloudflare dashboard (Workers & Pages, right-hand side).
- `CLOUDFLARE_API_TOKEN`: create it under My Profile → API Tokens with the "Edit Cloudflare Workers" template, plus the permission Account → D1 → Edit.

## Decisions

- **Python Worker, standard library only.** The backend needs no third-party packages, so nothing is bundled into the Worker. `pywrangler` (the bundling tool for Python Workers) cannot build its Pyodide environment on Windows; with no packages, plain `wrangler` deploys it on any OS. The `disable_python_external_sdk` compatibility flag makes the runtime use its built-in `workers` module.
- **A small router instead of FastAPI**, for the same reason. All routes are listed in one table in `app.py`.
- **Routes never touch the runtime.** They take a plain `ApiRequest` and return an `ApiResponse`; D1 and Workers AI sit behind two small interfaces (`Database`, `AiRunner`). Production plugs in D1 and Workers AI (`cloudflare.py`); tests plug in SQLite with the real migrations and a scripted model.
- **Rate limits are counted in D1**, one row per bucket and hashed address. The Workers rate limiting binding returned "internal error" when called from Python; the D1 counter works the same locally and live, is exact, and is reused for sign-in throttling.
- **Triage budget of 7.5 s** inside a 10 s contract, because a Python cold start happens before the budget's clock starts.
- **Two folders, one Worker in production.** The frontend is a plain Vite app; the backend Worker serves its build, so there is one live link and no cross-origin requests.
- **Timestamps are stored as UTC ISO strings.** The starter data uses `+05:30`; the seed normalises it so date comparisons in SQL are plain string comparisons.
- **Report type is not a database CHECK.** Types are admin-editable settings.
- **Settings merge over defaults.** Each stored settings object is merged over the defaults (`streetwise/settings.py`, kept equal to `streetwise.config.example.json` by a test), so a field added later still has a value on an older database.
- **Applied migrations are never edited.** Changes go in a new migration (for example `0003_shorter_model_timeout.sql`).
- **Follow tokens are stored hashed**, so a database leak does not expose private follow links. The token is random (`secrets.token_urlsafe`), compared in constant time, and a wrong token gets the same 404 as an unknown report.
- **Photos are stored in D1, in chunks.** D1 is the only storage in the brief's free stack, and a D1 row holds about 2 MB, so the base64 text is split into rows of at most 1,000,000 characters; a full 5 MB photo fits. The browser shrinks photos to at most 1600 px before upload, so most travel as a few hundred KB. The server decides the file type from the first bytes (JPG or PNG only), not from what the browser claims, and works out the size from the base64 length without decoding the whole photo.
- **Report statuses follow the route.** publish becomes `published`, needs_approval becomes `needs_review`, reject becomes `rejected`. Only `published`, `in_progress` and `fixed` (fixed in the last 30 days) are ever returned publicly.
- **Every report change is an event** in `report_events`: received (citizen), triaged (system, with type, priority and who decided), status changes. The follow page timeline is built from these events and never shows which staff member acted.
- **The public list says who decided** each report: the AI, the keyword rules, a staff member, or "example" for starter pack data.
- **Example data is flagged** with `is_example = 1`; the list and the card label it.
- **The map page loads lazily.** The follow page does not download MapLibre, so a citizen's private link opens fast on a weak connection.
- **Every network call from the browser has a timeout.** Reads retry once on a network failure; writes never retry, so a slow connection cannot send the same report twice.

- **The 30 day chart is plain SVG**, no chart library: two lines (reported, fixed), one axis, a hover and keyboard readout, direct line labels, a legend and a table view with the same numbers. It sits closed under the totals and loads only when opened, so the first view stays light. The two series colours were checked with a colour-blindness validator against the dark panel. Today's segment is dashed and its readout says "so far", because a day that is not over always looks like a drop. Rejected reports are not counted as reports.

### Staff area

- **Passwords: PBKDF2-HMAC-SHA256, 100,000 iterations, random 16-byte salt**, stored as `pbkdf2_sha256$100000$salt$hash`. The Workers Python runtime has **no `hashlib.pbkdf2_hmac`** (checked with a probe Worker), so the Worker derives the key with Web Crypto (`cloudflare.py`). The tests and `create_user.py` use `hashlib`; a test pins that both give the same bytes. 100,000 is the most Web Crypto allows on Workers. The count is stored in each hash, so it can change later without breaking old passwords.
- **Sessions are a random token in a cookie** (`HttpOnly; Secure; SameSite=Strict`, 12 hours), and only its SHA-256 is stored in D1, like follow tokens. The user and role are read from the database on every call, so removing someone's access or changing their role works at once, not when their session ends.
- **Every staff and admin route starts with `require_role`**, which answers 401 when signed out and 403 when the role is too low. Admin includes everything staff can do. The frontend hides admin screens from staff, but that is only convenience; the server decides.
- **Cross-site requests cannot act as staff.** The cookie is `SameSite=Strict`, and staff writes must be `application/json`, which a page on another site cannot send without a CORS permission this API never gives.
- **Sign-in gives one answer** for a wrong password, an unknown email and a removed account. An unknown email still runs the full hash, so it takes as long as a wrong password. Tries are limited to 5 a minute per email and 10 a minute per address, counted in D1 like the other rate limits.
- **Allowed status changes are one table** (`staff/review.py`): for example, nothing waiting for a person can be marked in progress or fixed, so nothing reaches the public without passing the rules or a person. A change only applies if the report is still in the status the staff member saw (`UPDATE … WHERE status = ? RETURNING id`); otherwise it is refused with "someone else changed this report".
- **"Decided by a person" means a person approved, edited, rejected or merged it.** Marking progress is not a decision about the report, so an AI-sorted report fixed by a crew still says "Sorted by AI".
- **The queue** holds reports waiting for a person, reports rejected by the rules and not yet checked (so staff can restore them), and published reports from the last 14 days that look like an older open report. The last group stays public meanwhile, because it passed the rules; staff merge it or keep it.
- **Duplicates**: an open report within 150 m that shares at least 20% of its meaningful words (Jaccard similarity, small stop-word list). Simple and explainable; it misses reports that describe the same problem in different words.
- **Merging** makes the report one more voice on the main report: the public card says "Reported by N people", and the citizen's follow link points to the main report. Reports already merged into it move with it.
- **Every change is logged.** Report changes go to `report_events` (who, field, old and new value, note); zone, settings and account changes go to `admin_events`. The audit log reads both. Passwords are never logged, only "password: changed".
- **Removing a person keeps the account** (`active = 0`), so the audit log still names who did what. An admin cannot remove or demote themselves, so the city is never left without an admin by accident.
- **Settings are saved whole, one top-level key at a time**, and checked on their own and together (reject types must be report types; the map centre must be inside the map area; one model attempt must fit the triage budget).

## Known limits

- **Cloudflare refuses the `Python-urllib` user agent on `workers.dev`** (403, error 1010) before the Worker runs. This is a platform rule, not this app's. `requests`, `httpx`, `aiohttp`, Node, axios, Go, Postman and curl are all accepted.
- **Sign-in uses more CPU than the free plan's stated 10 ms.** Measured live with `wrangler tail`: 20 to 27 ms CPU per sign-in (3 ms for a public read), and every attempt finished normally. If Cloudflare ever starts refusing it, the fix is a lower `ITERATIONS` in `staff/passwords.py`; that trades password strength for CPU, which is why it is not lowered now.
- **Sign-in throttling can lock out a real user** for up to a minute if someone keeps guessing their email. A minute is short on purpose.

## What is missing

- **Live push** (the one bonus item not built; see "Bonus items"). Updates use polling every 10 seconds.
- **The example data has fixed dates** (late September to 24 October 2026). As days pass, it slides out of the 30 day windows: the chart, replay, forecast and weekly summary show less of it each day, and only new reports fill them.
- **The model reads the text only.** The photo is stored and shown to staff, but not sent to the model, and the contract's `photo_url` is accepted and ignored.
- **Duplicates are word overlap.** Two reports of the same pothole in different words, or in Sinhala and English, are not matched. Duplicates are offered to staff; the citizen is not told at report time.
- **Chart days are UTC dates**, not Colombo days: settings have no time zone yet. A report at 3 am in Colombo counts on the previous day.
- **No password reset by email.** The free stack has no email service; an admin sets a new password on the People screen.
- **No paging.** The audit log shows the last 300 entries, the public list at most 1,000 reports.
- **No frontend unit tests.** The frontend is checked by the TypeScript compiler and by screenshots at laptop and 390 px width (headless Edge through the DevTools protocol), not by automated tests. The backend has 266 tests.
- **Rate limits are per address**, so people behind one shared mobile address share the 5 reports a minute.
- **New settings reach open pages on their next load.** The map reads type names and counter names once when it opens.
- **English only** on screen. The keyword rules know some Sinhala and Tamil words; the screens do not.
- **A fixed report cannot be reopened.** A new report about the same place starts again.

## Logins for marking

Made only for marking, on the live site: https://streetwise.krishan-dev.workers.dev/staff

| Role | Email | Password | Can do |
|---|---|---|---|
| Admin | `admin@gmail.com` | `admin12345678` | Everything: queue and reviews, plus zones, settings, audit log and people |
| Staff | `staff@gmail.com` | `staff12345678` | Queue, review actions (approve, edit, reject, merge), mark in progress and fixed |

These accounts exist only for marking and will be removed after the result. No real email is sent to these addresses; Streetwise sends no email.
