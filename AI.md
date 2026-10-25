# How I used AI

## Tools

- Claude Code (Opus) in VS Code: reading the starter pack, scaffolding, drafting code and tests, running the eval. I reviewed each change before committing.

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
| Day 1 | Used `Ajv.default` in a test | Wrong types: it ran, but the typecheck failed | Switched to the named `Ajv2020` export |

## The part I wrote myself

_To be decided._
