# How I used AI

## Tools

- Claude Code (Opus) in VS Code: reading the starter pack, scaffolding, drafting code and tests, running the eval. I reviewed each change before committing.

## Three places the AI was wrong

1. **It inflated the accuracy score.** The priority prompt it wrote had examples in brackets that were near copies of labelled reports ("dumped bags", "a broken lid"), which lifted priority accuracy from about 78% to 85%. I found it reading the misses: the "fixed" reports matched the examples word for word. The examples were replaced with ones not in the labelled set, and the README reports the honest number. The same check caught the eval script claiming "14 of 14 urgent reports published" because it hard-coded the route.
2. **It trusted SQLite to behave like D1.** Nulls inside D1 rows reach Python as `jsnull`, not `None`, so `reviewed_by is None` was false and all 240 example reports said "Checked by staff". All tests passed, because SQLite returns a real `None`. I spotted it in the live API output. `cloudflare.py` now converts every nested `jsnull`, and `scripts/smoke.py` checks for it against the running site after each deploy.
3. **It assumed the standard library was complete.** The plan hashed passwords with `hashlib.pbkdf2_hmac`, which the Workers Python runtime does not have. A probe Worker showed this before any code was written. Production now uses Web Crypto, and a test pins that it gives the same bytes as `hashlib`.

## Running log

Kept as I go, so the final write-up uses real events, not remembered ones.

| When | What the AI did | Wrong or weak? | How it was found and fixed |
|---|---|---|---|
| Day 1 | Set up Vite with the Cloudflare plugin and a Workers AI binding | Weak: did not foresee that the AI binding is remote-only, so local dev failed without a Cloudflare login | Dev server crashed with a missing API token error. Fixed by logging in; dev now calls the real model |
| Day 1 | Proposed `cross-env` to set an env var on Windows | Weak: an extra dependency for one flag | Replaced it with Vite's built-in `--mode` (later removed with the folder split) |
| Day 1 | Restarted dev servers several times | Wrong: on Windows, stopping the background task left orphaned `wrangler` and `workerd` processes holding port 8787, so every request hung | Requests to `/api/stats` hung too, which pointed at the server, not the code. Listed processes on port 8787, stopped them, started one clean server |
| Day 1 | Wrote the priority prompt with examples in brackets | **Wrong: the examples ("dumped bags", "a broken lid", "an item left on a pavement", "a slightly wet road") were near copies of labelled reports**, which inflated priority accuracy from about 78% to 85% | Noticed when reading the misses that the fixed reports matched the bracketed examples word for word. Replaced them with examples not in the labelled set and reran: 78%, the honest number |
| Day 1 | Wrote the eval script | Wrong: in rules mode it hard-coded `route: "publish"`, so it reported "14 of 14 urgent reports published" | The number contradicted the routing tests. The script now runs the real `decideRoute` |
| Day 1 | Wrote keyword rules for the fallback | Weak: written after reading all 40 labelled reports, so the 95%/93% rules score is optimistic | Kept the rules (they are only the fallback) and labelled the number as not honest in the README and eval history |
| Day 1 | Used `Ajv.default` in a test | Wrong types: it ran, but the typecheck failed | Switched to the named `Ajv2020` export (TypeScript backend, since replaced) |
| Day 1 | Ported the backend from TypeScript to Python with FastAPI, following the docs' `asgi.entrypoint(app)` | Wrong: the installed SDK has no `asgi.entrypoint`, and `pywrangler` (needed to bundle FastAPI) cannot build its Pyodide environment on Windows | Read the SDK source instead of the docs, then ran a small probe with plain `wrangler`. Moved to standard library only with a small router, which needs no bundling |
| Day 1 | Assumed the Workers rate limiting binding works from Python as it did from TypeScript | Wrong: every call from Python returned "internal error" | The probe tested each binding separately and isolated it. Replaced with a D1 counter, which is also exact where the binding was approximate (cut off at about 190 instead of 200) |
| Day 1 | Treated an empty D1 `first()` as Python `None` | Wrong: it returns `jsnull` | Seen in the probe output; `to_py()` in `cloudflare.py` maps `jsnull` to `None` |
| Day 1 | Cleaned up probe processes by matching "stdprobe" in command lines | Wrong: the cleanup command's own shell matched and was killed | Narrowed the match to `node.exe` and `workerd.exe` processes only |
| Day 1 | Wrote the eval script with `urllib` and its default user agent | Wrong: Cloudflare refuses `Python-urllib` on workers.dev (403, error 1010) | Tested 11 common user agents against the live link; only urllib is refused. The eval sends its own user agent, and the limit is in the README |
| Day 1 | Kept the 8.5 s triage budget from the TypeScript version | Weak: a Python cold start happens before that clock starts, so the worst case could pass the 10 s contract | Measured live latency split into network and server time; cut the budget to 7.5 s |
| Day 1 | Converted D1 results with `to_py()` and checked `row["reviewed_by"] is None` | **Wrong: nulls inside D1 rows arrive as `jsnull`, not `None`, so all 240 example reports claimed "Checked by staff"**. The SQLite tests passed because SQLite returns real `None` | Spotted in the API output while checking the frontend. `to_py()` in `cloudflare.py` now turns every nested `jsnull` into `None`, and `scripts/smoke.py` checks for it against a running site |
| Day 1 | Used MapLibre 6 the way older versions are used (default import, automatic worker) | Wrong: version 6 has named exports only, and Vite's pre-bundling broke its worker URL ("Worker failed to load"), so no map tiles loaded | The typecheck caught the import; a headless browser's console showed the worker error. Point MapLibre at its worker file with `setWorkerUrl` |
| Day 1 | Positioned the map with `.map { position: absolute }` | Wrong: MapLibre's own CSS (`.maplibregl-map { position: relative }`) loads later with the lazy map page and won, so the map collapsed to 0 px tall | The page DOM showed a 300 px default canvas and the map's load event never firing. Raised the selector to `.app .map` |
| Day 1 | Wrote a filter test expecting open potholes in zone Z-01 | Wrong: the example data has none there | Checked the seed data before touching the code; the filter was right and the test now uses a combination that exists |
| Day 1 | Tried to check the 390 px layout with headless Edge | Weak: Chromium will not lay out a window narrower than about 500 px, so the screenshot looked cut off when the page was not | Found a real overflow risk by reading the CSS instead (one-line descriptions in a grid could widen the page) and fixed it; the final 390 px check is done by hand in the browser's device toolbar |
| Day 1 | Planned password hashing with `hashlib.pbkdf2_hmac` | **Wrong: the Workers Python runtime does not have it** (CPython 3.12 dropped the fallback that worked without OpenSSL, and Pyodide has no OpenSSL) | A probe Worker listed what `hashlib` has before any code was written. Production uses Web Crypto's PBKDF2; a test pins that it gives the same bytes as `hashlib`, which the tests use |
| Day 1 | Keyed the settings form on the whole settings object | Wrong: every save would rebuild every form, so the "Saved" message vanished at once and other unsaved edits were lost | Caught reading the code before the build. Each form keeps its own draft and only the saved one changes |
| Day 1 | Gave the phone layout's report buttons `width: 100%` plus a left margin | Wrong: wider than the screen, so the page would scroll sideways at 390 px | Caught on review of the CSS; padding instead of margin |
| Day 1 | Imported the review screen's small map directly | Weak: MapLibre (1 MB) then loaded with every staff screen, not just the review | Seen in the build output. The small map is now lazy-loaded |
| Day 1 | Read a 2.2 s sign-in time as slow password hashing | Wrong: Python's `urllib` on Windows tries IPv6 for `localhost` first, which cost about 2 s | The server log said 110 ms and curl to the same server said 0.3 s. Live, `wrangler tail` measured 20 to 27 ms CPU per sign-in |
| Day 1 | Ordered the audit log by time only | Weak: events written in the same millisecond (received, triaged, status) came back in no fixed order | A test that relied on the order made it visible. The query adds the event id as a tie-breaker |
| Day 2 | Drew the 30 day chart with today as a normal day | **Wrong: today is not over, so both lines dived at the end**, which reads as a sudden drop. The axis also showed "7.5" reports | Seen by rendering the chart and looking at it, as the chart checklist requires. Today's segment is now dashed and says "so far"; the axis uses whole numbers |
| Day 2 | Created the review screen's small map once, at its first size | Wrong: the layout was still settling, so only a narrow strip of the map was drawn | A screenshot of the review screen showed it. The map now re-measures itself when its box changes size |
| Day 2 | Showed zone ids ("Z-02") in the staff queue | Weak: staff think in names | Seen in the same screenshots; the queue now shows zone names |

## The part I wrote myself

_To be decided._
