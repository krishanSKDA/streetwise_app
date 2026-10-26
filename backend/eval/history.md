# Eval history

One line per run of the eval script (`scripts/eval.py`; runs before the Python port used `scripts/eval.ts`). "Urgent published" counts reports labelled priority 4 or 5 that the route would have published without a person; it should be 0.

| When (UTC) | Run | Type, all 40 | Priority, all 40 | Type, hold-out 10 | Priority, hold-out 10 | Urgent published |
|---|---|---|---|---|---|---|
| 2026-10-25T10:47 | rules v1 (keywords written after reading all 40: optimistic) | 95% (38/40) | 93% (37/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T10:48 | gemma-4-26b prompt v1 | 98% (39/40) | 73% (29/40) | 100% (10/10) | 70% (7/10) | 0 of 14 |
| 2026-10-25T10:50 | gemma-4-26b prompt v2 (judge problem first) | 95% (38/40) | 85% (34/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T10:53 | gemma-4-26b prompt v3 (no label-like examples), 4.5s timeout | 98% (39/40) | 78% (31/40) | 100% (10/10) | 70% (7/10) | 0 of 14 |
| 2026-10-25T10:54 | llama-3.3-70b-instruct-fp8-fast prompt v3 | 100% (40/40) | 70% (28/40) | 100% (10/10) | 50% (5/10) | 1 of 14 |
| 2026-10-25T10:55 | llama-4-scout-17b-16e-instruct prompt v3 | 100% (40/40) | 70% (28/40) | 100% (10/10) | 60% (6/10) | 0 of 14 |
| 2026-10-25T10:56 | gemma-4-26b prompt v3, repeat run | 98% (39/40) | 80% (32/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T10:59 | LIVE gemma-4-26b prompt v3 | 98% (39/40) | 75% (30/40) | 100% (10/10) | 70% (7/10) | 0 of 14 |
| 2026-10-25T13:42 | python port: rules (optimistic, see README) | 95% (38/40) | 92% (37/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T13:44 | python port: gemma-4-26b prompt v3 (local) | 98% (39/40) | 78% (31/40) | 100% (10/10) | 70% (7/10) | 0 of 14 |
| 2026-10-25T13:52 | LIVE python worker, gemma-4-26b prompt v3 | 98% (39/40) | 80% (32/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T18:29 | final, live, gemma 4 26b | 98% (39/40) | 80% (32/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-25T18:34 | timing check, live | 98% (39/40) | 80% (32/40) | 100% (10/10) | 80% (8/10) | 0 of 14 |
| 2026-10-26T09:41 | http://localhost:8787 | 98% (39/40) | 78% (31/40) | 100% (10/10) | 70% (7/10) | 0 of 14 |
