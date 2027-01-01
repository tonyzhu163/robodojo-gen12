# RoboDojo Gen12

One Python program controls two robot arms across 12 RoboDojo tasks. It uses head-camera RGB, the task instruction and memory from the current episode. It uses no demonstrations, learned weights or hidden simulator state.

[Readable Python](reference/final.py) · [Compact policy](official/RGBCode/policy.py) · [Per-task results](docs/scorecard.md) · [Benchmark rules](TASK.md)

## Results

**The earlier policy scored 66.33% on unseen clean layouts.** The 7.33% score came from a separate test on the same seed with unfamiliar objects and 20 distractors per scene. Only the earlier policy has been tested on seed 1.

| Evaluation | Earlier policy · 60,225 bytes | Current policy · 49,884 bytes |
|---|---:|---:|
| Seed 0 · Clean practice | 351/480 (73.125%) | **355/480 (73.96%)** |
| Seed 1 · Clean test | **199/300 (66.33%)** | Not tested |
| Seed 1 · Randomized test | 22/300 (7.33%) | Not tested |

**Practice.** Each policy ran twice on the same 240 layouts, 20 per task. The current policy scored 176/240 and 179/240. It saves **10,341 bytes (17.17%)**. The small difference in practice scores tells us little about how it will perform on new scenes.

**Held-out evaluation.** Each seed-1 test used 25 layouts per task. Combining the two tests gives 221/600 (36.83%) for the earlier policy. The randomized score counts 15 missing results as failures. A separate check with repaired assets scored 32/300. The [evaluation report](docs/heldout.md) explains the launch failures, use of parallel runs and repair check.

Seed 2 remains untouched. These are local simulator results. We have made no leaderboard submission.

## How it works

```python
actions, memory = policy(rgb, instruction, memory)
```

The instruction selects a routine. The program moves the arms aside, finds objects in the image and estimates their positions using camera geometry. It ranks grasps and placements by reach and clearance, then converts them into joint targets for both arms.

Each episode starts with `memory=None`. When a queue of commands finishes, the program gets a fresh image. Some routines use it to correct a grasp or placement. Others continue a planned movement. All decision code, including task-specific rules, counts toward the byte total.

[Design choices and failed attempts](docs/choices.md) · [How we measured compression](docs/scorecard.md#where-the-size-reduction-came-from)

## Verify locally

From the repository root with [uv](https://docs.astral.sh/uv/) installed, run

```sh
unset PYTHONPYCACHEPREFIX RGB_TRACE
uv sync --locked --python 3.12
uv run --frozen python -B official/package_policy.py --check
uv run --frozen python -B tools/scorecard.py
uv run --frozen python -B -m unittest discover -s tests
```

These commands verify the frozen files and recorded results without running the simulator. The [reproduction guide](docs/compute.md) covers rebuilding the compact policy, the official launcher and checks that require private recordings.

Open [success versus program size](docs/practice.html) and [shared decisions](docs/primitives.html) locally in a browser to explore the interactive reports.

Frozen package `rgb-c31c613c5092d263` · [Runtime hashes](official/freeze.json) · [All file checksums](SHA256SUMS)
