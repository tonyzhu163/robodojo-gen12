# What survived compression?

> **First development round.** This page describes the 60,225-byte program through Full 09. See the [current scorecard](scorecard.md), [later design choices](choices.md) and [earlier independent evaluation](heldout.md).

**The 60,225-byte program scored 179/240 (74.58%) on its preselected run and 172/240 (71.67%) on an unchanged repeat.** The final expansion scored 175/240 in each of two runs. The expanded, consolidated and compact forms returned identical command bytes on every recorded input we compared. Their live physics outcomes still vary.

These are development results. All 12 tasks and all 20 clean seed-0 layouts per task were available during development. Each scheduled layout has equal weight. One additional win changes a task score by five percentage points and the aggregate by about 0.42 points. The native criterion is binary. A timeout, exception or missing scheduled layout scores zero. During this first development round we did not run seeds 1 or 2 or any cluttered variant. Comparisons to a generalization leaderboard would require those held-out results.

## One program at each size

[Open the interactive comparison](progress.html) · [Download the curve](curve.csv) · [Inspect per-layout outcomes](evidence.jsonl)

| Run | Change | UTF-8 bytes | Wins / 240 | Success | Missing | On frontier |
|---|---|---:|---:|---:|---:|---|
| P01 | Expand | 50,225 | 84 | 35.00% | 21 | Excluded |
| P02 | Expand | 95,994 | 123 | 51.25% | 0 | No |
| P03 | Expand | 126,760 | 152 | 63.33% | 0 | No |
| P04 | Expand | 138,729 | 171 | 71.25% | 2 | Excluded |
| P05 | Expand | 148,431 | 175 | 72.92% | 0 | No |
| P06 | Repeat | 148,431 | 175 | 72.92% | 0 | No |
| P07 | Consolidate | 143,183 | 176 | 73.33% | 0 | No |
| P08 | Compact | 60,225 | 179 | 74.58% | 0 | Yes |
| P09 | Repeat | 60,225 | 172 | 71.67% | 0 | No |

P01 and P04 include missing scheduled results. P01 received 220 responses for 240 scheduled attempts and P04 received 240. One and two of those responses, respectively, used replacement layouts. The replacements receive no credit. The frontier compares only complete runs. Each point represents an individual execution of one policy across all tasks. It records the best observed tradeoffs, including the variability among repeats. We fixed P08 as primary before the first compact run. A higher repeat cannot replace it.

During expansion, P02 to P05 gained 52 successes (+42.3% relative) while growing by 52,437 bytes (+54.6%). Success grew more slowly than source size on those two endpoints. Compression changed the comparison. P08 used 35,769 fewer bytes than P02 and gained 56 successes on the same 240 layouts. The evidence supports reducing the cost of this program. A scaling law about transfer to new tasks would need a different experiment.

## Two separate savings

1. **Algorithmic consolidation** reduced the [expanded program](../reference/expanded.py) from 148,431 bytes to 143,183, a saving of 5,248. This includes a 1,105-byte unused detector. Running the same source compactor on both readable versions gives 63,345 and 60,225 bytes. This second comparison puts the saving from consolidation at 3,120 bytes under fixed formatting. It overlaps the first measure.
2. **Syntactic compression** reduced the [consolidated program](../reference/consolidated.py) by a further 82,958 bytes to the [first compact build](../reference/initial-freeze.json). The total saving is 88,206 bytes, or 59.43%. Most of that reduction comes from source spelling.

The number of routines used by at least two tasks in fixed replay rose from 20 to 43. They still account for just 11.3% of the consolidated source by byte count. Packing, sweeping and hanging mugs account for 76,658 readable bytes across routines entered only by one of those tasks. See [the annotated source browser](reuse.html) and [the design notes](research.md) for how we counted.

## Which tasks are dependable?

Each run column gives successes out of 20. The last four columns count distinct scheduled layouts across the final expansion, its repeat and the compressed forms. A mixed outcome means that at least one run passed and at least one failed. Incomplete rows have a missing result in at least one run.

| Task | P05 | P06 | P07 | P08 | P09 | Always passed | Mixed | Always missed | Incomplete |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `stack_bowls` | 19 | 18 | 17 | 17 | 18 | 16 | 4 | 0 | 0 |
| `push_T` | 20 | 20 | 20 | 20 | 19 | 19 | 1 | 0 | 0 |
| `pack_objects_into_box` | 12 | 12 | 14 | 15 | 14 | 8 | 8 | 4 | 0 |
| `fold_clothes` | 14 | 18 | 19 | 18 | 16 | 11 | 9 | 0 | 0 |
| `hang_mugs` | 4 | 6 | 8 | 6 | 6 | 3 | 7 | 10 | 0 |
| `sweep_blocks` | 8 | 8 | 4 | 5 | 7 | 0 | 14 | 6 | 0 |
| `pour_liquid_into_cup` | 20 | 19 | 19 | 20 | 18 | 18 | 2 | 0 | 0 |
| `make_toast` | 12 | 10 | 9 | 12 | 8 | 4 | 12 | 4 | 0 |
| `arrange_largest_number` | 19 | 18 | 19 | 19 | 18 | 18 | 1 | 1 | 0 |
| `sort_nesting_dolls_by_size` | 19 | 17 | 18 | 19 | 18 | 16 | 3 | 1 | 0 |
| `store_laptop_and_headphones` | 8 | 9 | 9 | 8 | 10 | 5 | 7 | 8 | 0 |
| `stack_blocks` | 20 | 20 | 20 | 20 | 20 | 20 | 0 | 0 | 0 |
| **Total** | 175 | 175 | 176 | 179 | 172 | 138 | 68 | 34 | 0 |

Across the five runs, **138 of 240 layouts passed every time**, 68 had mixed outcomes and 34 always failed. Stacking blocks passed all 100 attempts on its 20 layouts. Sweeping had no layout that passed five times. Mug hanging failed all five times on ten layouts. A repeated aggregate therefore hides large differences in task reliability.

The compact source gained five packing successes across its two runs relative to the two expansions (29 versus 24). It lost four for sweeping (12 versus 16) and two for toast (20 versus 22). Those comparisons use the same 20 layouts per task. With real run-to-run variation and an adapter change, they cannot isolate an effect of source length.

## What changed on the same layouts?

The gain and loss columns compare corresponding scheduled layouts. A gain means a miss followed by a win. A loss means the reverse. A missing result makes a layout unpaired in this table and remains a failure in the aggregate score.

| Comparison | Both passed | Gains | Losses | Both missed | Unpaired |
|---|---:|---:|---:|---:|---:|
| P02 → P05 | 109 | 66 | 14 | 51 | 0 |
| P05 → P06 | 159 | 16 | 16 | 49 | 0 |
| P05 → P07 | 153 | 23 | 22 | 42 | 0 |
| P07 → P08 | 163 | 16 | 13 | 48 | 0 |
| P05 → P08 | 159 | 20 | 16 | 45 | 0 |
| P08 → P09 | 159 | 13 | 20 | 48 | 0 |
| P06 → P09 | 155 | 17 | 20 | 48 | 0 |

P05 and P06 show how identical totals can conceal changes on 32 layouts. P07 gained just one win in aggregate over P06, but 37 outcomes changed. The first compact run had 20 gains and 16 losses against P05. The compact repeat changed 33 of 240 matched results relative to P08. A second run on an existing layout tests repeatability. It adds no new evidence about unseen layouts.

The [fixed-camera comparisons](parity.json) include 511 recordings across all twelve tasks. Each compression step preserved the exact float64 bytes of 311,936 command rows across 17,349 calls, including queue boundaries and end flags. Just 80 recordings covered a complete run with synchronized termination. The [opening tests](opening.json) also matched 9,400 command rows on 240 single-view surveys, including the initial arm motion. Reusing the same inputs cannot establish agreement on images the policies never encountered.

A separate CPU test [interleaved the 511 streams](interleave.json) through the Python client and server adapters. Every lane received the same command stream as in isolation. We fixed a possible ordering problem in the adapter before P08. The former adapter failed five of six permutations in a three-lane unit test. We have no evidence that earlier live runs used those orderings. The updated transport and package metadata are additional differences between P07 and P08. The live score difference cannot be attributed to compression alone.

## How often did both repeats agree?

We counted wins on each layout twice with the expanded source (P05 and P06) and twice with the compact source (P08 and P09). Each cell is a number of layouts. We exclude P07 so each program has exactly two attempts.

| Expanded wins | Compact 0/2 | Compact 1/2 | Compact 2/2 |
|---|---:|---:|---:|
| 0 / 2 | 39 | 6 | 4 |
| 1 / 2 | 6 | 12 | 14 |
| 2 / 2 | 3 | 15 | 141 |

Of the 159 layouts that passed both expanded runs, 141 passed both compact runs. Three switched to two misses, one each in sweeping, toast and laptop storage. Four layouts made the reverse switch, two in laptop storage and one each in packing and mug hanging. Overall the two compact runs yielded **351 wins versus 350** for the two expanded runs, a difference of one win in 480 attempts on 240 distinct layouts. This is consistent with similar performance on the development panel. It does not establish statistical equivalence.

Two wins on the same layout do not guarantee reliable operation. This table makes it possible to see whether unchanged totals mask opposing gains and losses even after repeating both programs.

## Scope and cost

The [ledger](evidence.jsonl) contains 115 trials with 74 distinct policy hashes across 158 GPU allocations, including 6 failed allocations. We scheduled 4,764 attempts. The simulator returned 4,699 results, of which 4,694 matched scheduled layouts. The 5 extra results are replacements with no credit. The 70 missing scheduled results count as failures. These totals include short diagnostics and repeats, so they do not measure the number of unique layouts.

The first round of this restart used 31.9982 GPU-hours. Including previous allocations charged to the same budget, the total at this point was 99.0316 of the initial 100 GPU-hours. Earlier policies and observations were excluded from this study.

**Selected runtime** · `rgb-50f00402c61f255b`

**Development revision** · `553d5e9f8aa204cd5ecbc84248eabc58a1816cad`

**Policy SHA-256** · `50f00402c61f255b7c371a1a611aeafb579f76355444a6bf3f1745019aa39501`

**Freeze SHA-256** · `7289f9eed91ff47e9a29588498b9f66b91129f2a129a243e3b41e5aa560b4c44`

The development revision identifies the local study tree. For the standalone copy, verify the [13 original runtime hashes](../reference/initial-freeze.json). See the [journal](journal.md) for rejected approaches, the [protocol](../TASK.md) for the held-out split and the [reproduction guide](compute.md) for the commands.
