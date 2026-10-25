# How I used AI

## Tools

- Claude Code (Opus) in VS Code: scaffolding, reading the starter pack, drafting code that I then reviewed line by line.

## Running log

Kept as I go, so the final write-up uses real events, not remembered ones.

| When | What the AI did | Wrong or weak? | How I found it and what I did |
|---|---|---|---|
| Day 1 | Set up Vite with the Cloudflare plugin and a Workers AI binding | Weak: did not foresee that the AI binding is remote-only, so `vite dev` failed with no Cloudflare login | Dev server crashed with a missing API token error. Added `vite --mode offline`, which turns off remote bindings; the model is then unreachable, which also gives a manual test of the rules fallback |
| Day 1 | Proposed `cross-env` to set an env var for the offline script on Windows | Weak: an extra dependency for one flag | Replaced it with Vite's built-in `--mode` |

## The part I wrote myself

_To be decided._
