# Clean practice scorecard

**49,884 bytes · 355/480 (73.96%)** over two checks of the same 240 clean seed-0 layouts. The two runs used the same frozen files.

The first compact check scored 176/240 (73.33%). The planned repeat scored 179/240 (74.58%). Both succeeded on 157 of 240 layouts. Missing slots across the two runs totaled 0. The same layouts informed development. These rates cannot estimate performance on unfamiliar objects or clutter.

[Interactive comparison](practice.html) · [Shared decisions](primitives.html) · [Implementation choices](choices.md) · [Previous evaluation](heldout.md)

## Twelve tasks, twenty clean layouts each

Each run column shows wins out of 20. Full 08 and 09 used the previous 60,225-byte freeze. H07 and H07R isolated smoothing. W01 combined the selected behavior changes. W02 consolidated the algorithms. W03 shortened the source. For W03 and W03R, Both means both won, Split means one won and one lost, and Gap counts layouts missing either outcome. All gaps score zero for each missing run.

| Task | Full 08 | Full 09 | H07 | H07R | W01 | W02 | W03 | W03R | Both | Split | Gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `arrange_largest_number` | 19 | 18 | 19 | 19 | 19 | 19 | 19 | 19 | 19 | 0 | 0 |
| `fold_clothes` | 18 | 16 | 18 | 18 | 17 | 16 | 17 | 18 | 15 | 5 | 0 |
| `hang_mugs` | 6 | 6 | 7 | 6 | 10 | 6 | 6 | 6 | 5 | 2 | 0 |
| `make_toast` | 12 | 8 | 12 | 12 | 12 | 10 | 10 | 15 | 9 | 7 | 0 |
| `pack_objects_into_box` | 15 | 14 | 15 | 13 | 11 | 10 | 14 | 12 | 11 | 4 | 0 |
| `pour_liquid_into_cup` | 20 | 18 | 20 | 18 | 20 | 19 | 19 | 19 | 19 | 0 | 0 |
| `push_T` | 20 | 19 | 19 | 19 | 20 | 20 | 20 | 19 | 19 | 1 | 0 |
| `sort_nesting_dolls_by_size` | 19 | 18 | 17 | 16 | 17 | 17 | 15 | 16 | 14 | 3 | 0 |
| `stack_blocks` | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 0 | 0 |
| `stack_bowls` | 17 | 18 | 18 | 19 | 18 | 19 | 16 | 19 | 16 | 3 | 0 |
| `store_laptop_and_headphones` | 8 | 10 | 14 | 15 | 14 | 12 | 14 | 10 | 7 | 10 | 0 |
| `sweep_blocks` | 5 | 7 | 4 | 7 | 9 | 4 | 6 | 6 | 3 | 6 | 0 |
| **Total** | 179 | 172 | 183 | 182 | 187 | 172 | 176 | 179 | 157 | 41 | 0 |

## What changed on the same layouts?

Up and down count layouts where the average success rose or fell. Change is the average gain in wins per 240. We paired outcomes within each layout, kept repeats together and resampled 20 layouts with replacement inside each task. The final column gives the central 95% of this empirical distribution. It describes sensitivity to the practice sample. It cannot account for adaptive selection or extrapolate to a new seed.

| Paired comparison | Up | Down | Missing slots | Change | Central 95% |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full 08 → Full 09 | 13 | 20 | 0 | -7 | -18 to +4 |
| V01 → H07 | 26 | 16 | 0 | +10 | -2 to +23 |
| H07 → H07R | 15 | 16 | 0 | -1 | -12 to +10 |
| H07 → W01 | 19 | 15 | 0 | +4 | -7 to +15 |
| W01 → W02 | 13 | 28 | 0 | -15 | -27 to -3 |
| W02 → W03 | 21 | 17 | 0 | +4 | -8 to +16 |
| W03 → W03R | 22 | 19 | 0 | +3 | -9 to +15 |
| Full 08 → W03 | 19 | 22 | 0 | -3 | -15 to +9 |
| Both old → both new | 32 | 28 | 0 | +2.0 | -7.5 to +11.5 |

### Which tasks gained or lost across the two freezes?

We count both attempts at each freeze. The first two numeric columns give successes out of 40 per task. A layout can gain one or two successes and contributes at most once to the Up column. The same rule applies to losses.

| Task | Full 08 + Full 09 | W03 + W03R | Up | Down | Missing slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| `arrange_largest_number` | 37 | 38 | 1 | 0 | 0 |
| `fold_clothes` | 34 | 35 | 4 | 3 | 0 |
| `hang_mugs` | 12 | 12 | 2 | 2 | 0 |
| `make_toast` | 20 | 25 | 7 | 3 | 0 |
| `pack_objects_into_box` | 29 | 26 | 1 | 4 | 0 |
| `pour_liquid_into_cup` | 38 | 38 | 1 | 1 | 0 |
| `push_T` | 39 | 39 | 0 | 0 | 0 |
| `sort_nesting_dolls_by_size` | 37 | 31 | 2 | 6 | 0 |
| `stack_blocks` | 40 | 40 | 0 | 0 | 0 |
| `stack_bowls` | 35 | 35 | 3 | 2 | 0 |
| `store_laptop_and_headphones` | 18 | 24 | 6 | 2 | 0 |
| `sweep_blocks` | 12 | 12 | 5 | 5 | 0 |
| **Total** | 351 | 355 | 32 | 28 | 0 |

Each task has 40 and 40 scheduled outcomes on 20 layouts. Up and down count layouts by the sign of their change in average success. Both groups count missing slots as losses.

Average change +2.00 wins per 240. The central 95% of paired resamples runs from -7.50 to +11.50 wins. This only describes sensitivity to the composition of the development panel.

### How often did earlier wins persist?

Each of the 240 layouts contributes to one cell. Rows count wins on the two earlier checks and columns count wins on the two current checks. The bottom-left data cell counts layouts that went from two wins to zero. Missing outcomes receive zero credit. Two trials give limited evidence about the reliability of a particular maneuver.

| Earlier wins | Current 0 / 2 | Current 1 / 2 | Current 2 / 2 | Layouts |
| --- | ---: | ---: | ---: | ---: |
| 0 / 2 | 30 | 11 | 7 | 48 |
| 1 / 2 | 5 | 14 | 14 | 33 |
| 2 / 2 | 7 | 16 | 136 | 159 |
| **Layouts** | 42 | 41 | 157 | 240 |

## Did frequently revisited positions do better?

The two-, three- and ten-layout pilots used the beginning of each official task list. The table groups positions within that list, starting at one. Short slots count all scheduled attempts in those pilots across both development rounds. Short returns count matching results. Extra simulator replacements are excluded. The last two columns show the two full checks per freeze, with all 12 tasks equally represented.

| Positions | Layouts | Short slots | Short returns | Earlier compact | Current compact |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1–3 | 36 | 504 | 495 | 58/72 (80.56%) | 61/72 (84.72%) |
| 4–10 | 84 | 532 | 525 | 124/168 (73.81%) | 124/168 (73.81%) |
| 11–20 | 120 | 0 | 0 | 169/240 (70.42%) | 170/240 (70.83%) |

Is a single task driving the gap? We subtract the success rate at positions 11–20 from the rate at positions 1–3. The next three columns count tasks where early positions scored higher, the same or lower. The final column gives the range of percentage-point differences after omitting one task at a time. We keep repeats of each layout together and count missing outcomes as losses.

| Check | Gap (pp) | Higher | Tied | Lower | Omit one task (pp) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full 08 + Full 09 | +10.1 | 8 | 2 | 2 | +5.6 to +12.3 |
| H07 + H07R | +9.0 | 8 | 2 | 2 | +6.4 to +10.8 |
| W01 | -3.3 | 4 | 4 | 4 | -8.2 to +2.7 |
| W02 | +8.6 | 5 | 5 | 2 | +4.2 to +11.8 |
| W03 | +16.9 | 7 | 4 | 1 | +13.0 to +21.5 |
| W03R | +10.8 | 5 | 5 | 2 | +3.6 to +13.3 |
| W03 + W03R | +13.9 | 7 | 4 | 1 | +8.5 to +16.2 |

The direction reversed in W01. This is an exploratory breakdown of the same scores. Every position appeared in full development runs. Differences can reflect layout difficulty, order or simulation variation. They cannot measure transfer to a new seed or identify a causal effect of extra practice.

## Regression checks

The predeclared checks for the last wave were 172/240 overall and 125/140 on digits, folding, pouring, T, dolls and both stacking tasks. We also flag any drop of at least four wins below that task's minimum across the three complete controls U03, V01 and V02. The contact trio contains packing, sweeping and mug hanging. The pair contains toast and laptop storage. These checks guide selection and do not establish statistical equivalence. An interruption leaves the scheduled denominator unchanged.

| Program | All / 240 | Seven / 140 | Trio / 60 | Pair / 40 | Missing | Flagged tasks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| U03 | 178 | 128 | 25 | 25 | 0 | — |
| V01 | 173 | 129 | 23 | 21 | 0 | — |
| V02 | 175 | 130 | 27 | 18 | 0 | — |
| H07 | 183 | 131 | 26 | 26 | 0 | — |
| H07R | 182 | 129 | 26 | 27 | 0 | — |
| W01 | 187 | 131 | 30 | 26 | 0 | — |
| W02 | 172 | 130 | 20 | 22 | 0 | — |
| W03 | 176 | 126 | 26 | 24 | 0 | — |
| W03R | 179 | 130 | 24 | 25 | 0 | — |

## Observed frontier

Within each source digest we pool every scheduled full check, including interruptions. A point remains when no other measured program uses at most as many bytes and scores at least as well, with one strict improvement. A point on this curve can reflect run variation.

| Program | Bytes | Wins | Slots | Missing | Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| W03 + W03R | 49,884 | 355 | 480 | 0 | 73.96% |
| U02 | 59,276 | 179 | 240 | 0 | 74.58% |
| W01 | 121,912 | 187 | 240 | 0 | 77.92% |

### Sensitivity to interrupted runs

This second view removes whole interrupted checks, then recomputes the frontier. It never drops individual misses from a retained check.

| Program | Bytes | Wins | Slots | Missing | Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| W03 + W03R | 49,884 | 355 | 480 | 0 | 73.96% |
| U02 | 59,276 | 179 | 240 | 0 | 74.58% |
| W01 | 121,912 | 187 | 240 | 0 | 77.92% |

## All full checks

The parent column identifies the comparison source. A repeat can have a different outcome despite identical bytes. The [clean candidate ledger](study.json) also includes short screens and rejected changes. The [initial ledger](evidence.jsonl) covers Full 01 through Full 09.

| Check | Parent | Phase | Bytes | Wins / 240 | Rate | Missing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full 01 | — | expand | 50,225 | 84 | 35.00% | 21 |
| Full 02 | Full 01 | expand | 95,994 | 123 | 51.25% | 0 |
| Full 03 | Full 02 | expand | 126,760 | 152 | 63.33% | 0 |
| Full 04 | Full 03 | expand | 138,729 | 171 | 71.25% | 2 |
| Full 05 | Full 04 | expand | 148,431 | 175 | 72.92% | 0 |
| Full 06 | Full 05 | repeat | 148,431 | 175 | 72.92% | 0 |
| Full 07 | Full 06 | algorithmic | 143,183 | 176 | 73.33% | 0 |
| Full 08 | Full 07 | formatting | 60,225 | 179 | 74.58% | 0 |
| Full 09 | Full 08 | repeat | 60,225 | 172 | 71.67% | 0 |
| U01 | Full 07 | algorithmic | 142,298 | 171 | 71.25% | 0 |
| U02 | U01 | formatting | 59,276 | 179 | 74.58% | 0 |
| U03 | U01 | expand | 131,434 | 178 | 74.17% | 0 |
| V01 | U03 | algorithmic | 122,555 | 173 | 72.08% | 0 |
| V02 | V01 | formatting | 52,969 | 175 | 72.92% | 0 |
| V02R | V02 | repeat | 52,969 | 162 | 67.50% | 20 |
| H07 | V01 | expand | 122,758 | 183 | 76.25% | 0 |
| H07R | H07 | repeat | 122,758 | 182 | 75.83% | 0 |
| W01 | H07 | expand | 121,912 | 187 | 77.92% | 0 |
| W02 | W01 | algorithmic | 116,292 | 172 | 71.67% | 0 |
| W03 | W02 | formatting | 49,884 | 176 | 73.33% | 0 |
| W03R | W03 | repeat | 49,884 | 179 | 74.58% | 0 |

## Where the size reduction came from

The first table builds the same readable programs with three fixed compactors. These are CPU size controls. Only exact program digests in the scored tables above have full live measurements. Smoothed is H07, next is W01 and final is W02.

| Source | Readable | Tight | Spelling | Lexicon ESPRL |
|---|---:|---:|---:|---:|
| expanded | 148,431 | 63,345 | 62,828 | 62,474 |
| consolidated | 143,183 | 60,225 | 59,852 | 59,484 |
| unified | 142,298 | 59,276 | 58,933 | 58,540 |
| choices | 131,434 | 56,036 | 55,765 | 55,262 |
| shared | 122,555 | 53,222 | 52,969 | 52,420 |
| smoothed | 122,758 | 53,303 | 53,050 | 52,501 |
| next | 121,912 | 52,955 | 52,655 | 52,155 |
| final | 116,292 | 50,849 | 50,405 | 49,884 |

| Fixed compactor | Formatting | Consolidation | Behavior edits |
|---|---:|---:|---:|
| tight | 965 | 5,869 | 3,507 |
| spelling | 894 | 5,965 | 3,482 |
| lexicon | 741 | 6,057 | 3,543 |

The second table accounts for the 10,341-byte reduction from Full 08 to W03. Each row holds one compactor fixed on every transition. Formatting covers switching compactors at the two ends. The behavior column includes net savings from edits that could change commands. The three rows are alternative decompositions of the same saving.

For the last wave alone, W01 → W02 saved 5,620 readable bytes. Holding Spelling fixed, the same consolidation saved 2,250 bytes. W02 → W03 then saved 66,408 bytes of raw Python, including 521 beyond Spelling. These measures overlap.

## How much of the behavior did replay cover?

W01 → W02 and W02 → W03 used the same histories. Each comparison matched commands and termination markers on 23,227 calls out of 24,162 recorded frames. The programs ended before they could consume the remaining 935 frames. The last two columns split the combined history counts by whether both programs ended on the last call of a complete recording. The other histories can stop with further actions or images outstanding. The separate 240 opening views are excluded from this table.

| Task | Core | Supplement | Same endpoint | Other prefixes |
| --- | ---: | ---: | ---: | ---: |
| `arrange_largest_number` | 32 | 0 | 1 | 31 |
| `fold_clothes` | 23 | 0 | 0 | 23 |
| `hang_mugs` | 65 | 18 | 31 | 52 |
| `make_toast` | 53 | 15 | 19 | 49 |
| `pack_objects_into_box` | 54 | 30 | 12 | 72 |
| `pour_liquid_into_cup` | 29 | 6 | 3 | 32 |
| `push_T` | 17 | 0 | 1 | 16 |
| `sort_nesting_dolls_by_size` | 59 | 12 | 3 | 68 |
| `stack_blocks` | 11 | 3 | 0 | 14 |
| `stack_bowls` | 26 | 3 | 0 | 29 |
| `store_laptop_and_headphones` | 86 | 24 | 16 | 94 |
| `sweep_blocks` | 56 | 27 | 28 | 55 |
| **Total** | 511 | 138 | 114 | 535 |

Some images came from earlier versions with different actions. We compare what the two candidate programs would send on those fixed inputs. The comparison cannot rule out differences on later images in closed-loop control.

## Scope and compute

The two development ledgers cover 206 trials and 10,036 scheduled slots. There were 9,876 matching results, 160 missing slots and 5 out-of-range returns. All 9,881 returned episodes include repeated practice and diagnostics. Only scheduled outcomes can earn credit. The allocation time was 69.6993 GPU-hours, including failed attempts. This subtotal excludes independent evaluation and earlier projects.

Across 388 official confirmation task logs, 6 contained a GPU narrowphase error 700. Storage accounted for 6. These logs account for 90 missing scheduled slots. A collision stack warning preceded the error in 4 cases. Invalid poses were logged before the error in 6 cases. The largest collision stack request across the logs was 208,823,616 bytes. Temporal order alone cannot establish the cause. The [incident index](incidents.json) lists the recorded events.

The compact experiment used source commit `9ee5f59a498735e5c25785439e8fb968031f03ab` and launcher `dd862980b0c7eb9ab68fbc21e6d3b68760ed8e30` in the private research tree. The standalone release has its own history. Compare the [manifest](../official/freeze.json) to the recorded job fingerprints to identify the exact runtime.

[How to verify](compute.md) · [Rules](../TASK.md)
