# One RGB program for twelve RoboDojo tasks

**49,884 bytes.** On the 12 clean seed-0 tasks the frozen Python program scored **176/240 (73.33%)** and **179/240 (74.58%)** in a planned repeat. That is 355/480 (73.96%) over two passes through the same 240 practice layouts. Both runs returned every scheduled result. The same code changed outcomes on 41 layouts, gaining 22 wins and losing 19 on the repeat.

[Read the policy](reference/final.py) · [Compact program](official/RGBCode/policy.py) · [Per-task results](docs/scorecard.md) · [Verify with uv](docs/compute.md)

**Generalization remains unmeasured for this program.** We developed it using only the official clean seed-0 layouts. Every randomized scene remains outside development. A [previous 60,225-byte policy](docs/heldout.md) scored 199/300 clean and 22/300 randomized on seed 1. Its separate repaired-assets run scored 32/300 randomized. Those results are a warning about transfer. They do not score the new program. Seed 2 remains untouched.

## Does compression preserve performance?

| Run | Change | Python bytes | Clean wins | Missing |
| --- | ---: | ---: | ---: | ---: |
| Full 08 | Earlier compact source | 60,225 | 179/240 | 0 |
| Full 09 | Identical repeat | 60,225 | 172/240 | 0 |
| H07 | Smoothing | 122,758 | 183/240 | 0 |
| H07R | Identical repeat | 122,758 | 182/240 | 0 |
| W01 | Last changes to behavior | 121,912 | 187/240 | 0 |
| W02 | Consolidated algorithms | 116,292 | 172/240 | 0 |
| W03 | Final source formatting | 49,884 | 176/240 | 0 |
| W03R | Identical repeat | 49,884 | 179/240 | 0 |

Compared with the earlier compact source, the new one saves **10,341 bytes (17.17%)**. At a fixed final compactor, consolidating algorithms accounts for 6,057 bytes of that difference, edits to behavior for 3,543 and switching compactors for 741. The [size table](docs/scorecard.md#where-the-size-reduction-came-from) also measures the other two fixed compactors.

Relative to the earlier program's 351/480 (73.125%), the paired change averaged **+2.0 wins per 240** on the practice layouts. The central 95% of within-task paired resamples spanned -7.5 to +11.5. The largest gain and loss in the paired task totals were `store_laptop_and_headphones` (+6/40) and `sort_nesting_dolls_by_size` (-6/40). The weakest final totals were `hang_mugs` (12/40), `sweep_blocks` (12/40), `store_laptop_and_headphones` (24/40). We selected the shorter source using clean practice results. This comparison cannot establish equal performance under live physics or on new scenes.

**Practice was uneven.** Across both runs the first three positions per task scored 61/72 (84.72%). Positions 4–10 scored 124/168 (73.81%) and positions 11–20 scored 170/240 (70.83%). The [shorter pilots](docs/scorecard.md#did-frequently-revisited-positions-do-better) used the beginning of each task list. All positions were seen during development. Unequal difficulty could also explain a gap.

[Explore success versus bytes](docs/practice.html) to inspect every full check, including interrupted runs. Each point pools identical policy sources by digest. Select two trials to compare their individual layouts. The complete-run view is a sensitivity check. Open both HTML reports locally in a browser. They work offline.

## How it controls the robot

```python
actions, memory = policy(rgb, instruction, memory)
```

Each episode starts with `memory=None`. The program parks both arms, estimates object locations from the head camera and uses the instruction to choose a routine. Geometric tests select feasible grasps, handoffs and placements. Inverse kinematics converts them to 14-dimensional absolute joint targets. Each time a queue runs out, a routine can use the new image to recover. A [camera-use check](docs/choices.md#when-does-a-later-image-reach-the-controllers-vision-routines) found evidence of later pixel use in 374 of 488 recordings that reached a third call. Some motions run open loop. Returning `([], None)` ends the episode.

The program uses no demonstrations, neural networks, learned weights, task or seed identifiers, recorded trajectories or simulator state. It uses specialized rules as well as shared geometry. Every decision counts toward the byte total. The [adapter](official/RGBCode/deploy.py) and [server](official/RGBCode/model.py) pass only the official instruction and head RGB into the policy and keep episode memories separate.

[Explore which decisions matter](docs/primitives.html). Restricting candidate placement sites changed queues on four task families. Disabling grip-sensitive smoothing changed queues on all twelve. These interventions test decisions on recorded inputs. They do not show that each decision increases the success rate. The [design notes](docs/choices.md) include unsuccessful ideas and examples of apparent reuse that failed the same test.

## Reproduce locally

```sh
unset PYTHONPYCACHEPREFIX RGB_TRACE
uv sync --locked --python 3.12
uv run --frozen python -B official/package_policy.py --check
uv run --frozen python -B tools/scorecard.py
uv run --frozen python -B -m unittest discover -s tests
```

Both compression steps matched 427,573 command rows on 23,227 calls across 649 recorded histories, plus 9,400 rows on 240 opening views. Early termination left 935 recorded frames unused. Only 114 histories ended on the same call as a complete recording. The [verification guide](docs/compute.md) distinguishes portable checks from tests requiring the private archive. The [experiment specification](TASK.md) defines the sealed evaluation.

| Frozen artifact | Identifier |
|---|---|
| Official package | `rgb-c31c613c5092d263` |
| Program SHA-256 | `c31c613c5092d263909498bce5927557532acf67040265dfc12d2401ec5b740a` |
| Manifest SHA-256 | `fce00c8fb861207ece539e18923495cba419de1a0291234f2321a432cb9ef325` |

[Runtime hashes](official/freeze.json) · [All file hashes](SHA256SUMS) · [Initial research question](docs/research.md) · [First-round journal](docs/journal.md)
