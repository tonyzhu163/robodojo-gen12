# What happened on the previous freeze

This page reports an earlier program. The current [49,884-byte candidate](../official/freeze.json) has no independent score. We kept its development to the 12 clean seed-0 tasks. The project has seen aggregate seed-1 results for the earlier program. Seed 2 is the untouched evaluation seed.

## Which source was evaluated?

The first release contained **60,225 bytes** of policy source. Its local root commit was `69dae32f952f38f821faf1de4e3722cbf7bccad2`, with [frozen runtime manifest](../reference/initial-freeze.json) and policy digest `50f00402c61f255b7c371a1a611aeafb579f76355444a6bf3f1745019aa39501`. Rebuild that program from [consolidated.py](../reference/consolidated.py) with [tight.py](../tools/tight.py). The current program has a different digest.

The independent run used the official task overrides, a joint-action policy and native [RoboDojo evaluation](https://robodojo-benchmark.com/doc/usage/quick-evaluation/). Each task contributed 25 clean and 25 randomized slots on seed 1. We took no image or action traces. There was no leaderboard submission.

| Condition | Wins | Scheduled | Missing | Success |
|---|---:|---:|---:|---:|
| Clean | 199 | 300 | 0 | 66.33% |
| Randomized | 22 | 300 | 15 | 7.33% |
| Combined | 221 | 600 | 15 | 36.83% |

Randomized stacking timed out after 10 responses with three successes. The other 15 scheduled slots scored zero. No replacement indices earned credit.

Eleven randomized launches aborted before their first simulator reset or control step. Three emitted empty all-zero placeholders. Another worker had already started the same release on the same official layouts. We recorded the assignment to the earliest matching peer simulations **after they launched and before reading their scores**. This amended the original procedure. We excluded the duplicate clean and stacking results. Counting the pre-reset aborts as losses instead gives 3/300 randomized and 202/600 overall.

## One separate asset check

Eleven randomized tasks and clean pouring logged shader compiler errors. We ran one separate verification of randomized seed 1 using the same program and repaired official assets. There was no second clean run. All 300 randomized slots returned results, with **32 wins (10.67%)**. We keep the original score above.

| Diagnostic | Original | Repaired |
|---|---:|---:|
| Wins on the 285 jointly observed slots | 22 | 23 |
| Wins on the 15 previously missing slots | No results | 9 |
| Shader compiler error messages | 2,340 | 0 |
| Missing module messages | 52 | 0 |

Four common slots switched to success and three switched to failure. The 10-win increase includes nine wins from previously missing slots. The shader compiler and module errors disappeared. Four missing shader node messages remained, down from 59. One repeat with different worker scheduling cannot isolate a rendering effect on success. The old program still failed most scenes with randomized objects and clutter.

The original and selected peer jobs consumed 4.6281 GPU-hours, including one co-scheduled redundant task. The separate verification consumed 1.2519 GPU-hours. The project ledger also charges duplicate jobs outside these two subtotals.

## Evidence boundary

Only aggregate results and checksums are included here. Raw receipts stay private. These hashes identify the two local evidence packages and the two summary files, in the same order as the tables. A checksum alone cannot independently establish the scores.

| Package | SHA-256 of file inventory | SHA-256 of report |
|---|---|---|
| Original | `1c2e8797f06d97cbec80e9fb0edfa99c6c167f5339bb70b4a15d8e78a73d4305` | `6567ab2ce1ce21aad973bff88b642afabe1e7265266178582936b7eae62a050f` |
| Repaired | `bab90ad56679a769373fc7436f76b5112c1efa011378e386693b199a293c1026` | `26c237965b1679844355faabb6dd0ce887bdf19f508d7ea07656eb7a2137dd08` |

[Current practice scorecard](scorecard.md) · [First development round](results.md) · [Protocol](../TASK.md)
