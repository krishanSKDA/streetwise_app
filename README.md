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
| `backend/scripts/` | `eval.py` (accuracy on the labelled reports), `smoke.py` (checks a running site), `build_seed.py` (generated migration 0002) |
| `backend/tests/` | pytest. Routes run against SQLite built from the real migrations |
| `frontend/` | React + Vite app. In dev it proxies `/api` to the backend on port 8787 |
| `frontend/src/pages/` | `MapPage` (public map, list, report form, report card) and `FollowPage` (private status page) |
| `frontend/src/map/` | MapLibre map: clustered pins, zones, report pin placement |

## API

| Route | Who | Purpose |
|---|---|---|
| `GET /api/config` | public | City name, map area, report types, sizes and counter names, from the settings table |
| `GET /api/zones` | public | The zones with their status, pause reason and date |
| `GET /api/stats` | public | Live totals: open, fixed in the last 30 days, fixed in total |
| `GET /api/reports?type=&zone=&status=` | public | Open reports and reports fixed in the last 30 days. Never anything waiting for a person, no tokens, no private fields |
| `POST /api/reports` | public, 5 a minute per address | Create a report: checks, triage, routing; returns the id and the private follow link |
| `GET /api/reports/{id}/follow?token=` | link holder | The follow page: status and each step with its time. A wrong token and an unknown id get the same 404 |
| `GET /api/reports/{id}/photo` | public, or link holder | The photo, for public reports or with the follow token |
| `POST /api/triage` | marker, 200 a minute per address | The contract endpoint. Stores nothing |

## Run it locally

Needs [uv](https://docs.astral.sh/uv/), Node 22.12 or newer, and a free Cloudflare account (Workers AI has no local version, so dev calls the real model).

```sh
npm run install:all                 # backend: uv sync + wrangler; frontend: npm install
cd backend
npx wrangler login
npm run db:migrate:local            # schema + example data into a local D1
npm run dev                         # API on http://localhost:8787
# second terminal
cd frontend && npm run dev          # app on http://localhost:5173
```

## Tests

```sh
npm test                            # from the root; runs `uv run pytest` in backend/
```

No network or Cloudflare account needed. The tests cover the routing rules (including precedence), the fallback when the model fails, hangs, returns invalid output or is switched off, retries and the time budget, input checks, zone lookup, the contract schema, and the API end to end on SQLite with the real migrations: the citizen journey, what the public may and may not see, follow-link security and photos.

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
cd .. && npm run deploy             # builds frontend/, deploys backend/ with it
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

| Run | Type | Priority | Priority within 1 | Urgent (P4/P5) published without a person |
|---|---|---|---|---|
| Live, Gemma 4 26B, all 40 | 98% | 80% | 95% | 0 of 14 |
| Live, Gemma 4 26B, hold-out 10 | 100% | 80% | 90% | 0 of 4 |

Priority varies between 75% and 80% across runs at temperature 0.

Models compared on the same prompt (all 40): Llama 3.3 70B scored 100% type and 70% priority, but published one P4 hazard without a person and costs about 4 times as much. Llama 4 Scout scored 100% type, 70% priority and was the fastest. Gemma was chosen for the best priority accuracy and the lowest cost per call on the free allowance.

**Keyword rules alone** score 95% type and 92% priority on the 40, but that number is not honest: the keywords were written after reading all 40 reports, so they partly memorise them. Expect much lower on unseen reports. The rules exist so that no report is lost when the model is down, not to compete with it.

### Three reports it gets wrong

_To be finalised with the last eval run._ Candidates from the current runs:

- **r-0135 "Bin lid broken at the bus stand"**: expected P1, model says P4. The model treats "bus stand" as a hazard location even though a broken lid cannot hurt anyone.
- **r-0120 "Storm drain grate missing, water and a big open hole"**: expected flooding, model says pothole. Both are defensible; the label treats drain fittings as flooding, the model reads "open hole" as road damage.
- **r-0128 "Pothole at the roundabout, motorbikes braking hard"**: expected P3, model says P4. It reads hard braking as a near accident.

The model's confidence is almost always 0.8 to 1.0, so the confidence rule rarely sends anything to a person. High priority does that work instead.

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

## Known limits

- **Cloudflare refuses the `Python-urllib` user agent on `workers.dev`** (403, error 1010) before the Worker runs. This is a platform rule, not this app's. `requests`, `httpx`, `aiohttp`, Node, axios, Go, Postman and curl are all accepted.

## What is missing

_To be written._
