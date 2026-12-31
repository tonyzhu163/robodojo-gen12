# How much manipulation fits in a program?

> **First development round.** This page describes the 60,225-byte program through Full 09. See the [current scorecard](scorecard.md), [later design choices](choices.md) and [earlier independent evaluation](heldout.md).

Can one small Python program see a tabletop, read an English instruction and solve varied two-arm tasks on unseen objects? [TASK.md](../TASK.md) defines the experiment. [The journal](journal.md) records choices and failures. [The results](results.md) distinguish development from independent evaluation.

Jiayi Weng's [Beating Neural Nets with Code](https://trinkle23897.github.io/beating-neural-nets/) and its [pen-spinning brief](https://trinkle23897.github.io/beating-neural-nets/prompts/unitree/TASK.md) motivated this experiment. That controller handles one dynamical system. Here, the camera must disambiguate shape, pose and intended action across twelve instructions. A surprising result would be a compact program retaining most of its clean performance when both the objects and the clutter change. A high clean development score alone cannot establish that.

Our first test of reuse tried one pickup motion on a solid block and the wall of an open vessel. The 9,038-byte controller scored 3/3 on blocks and 0/3 on bowls. Over twenty layouts it fell to 10/20 on blocks and stayed at 0/20 on bowls. A shared arm routine alone was insufficient. We needed to infer different contact points from the same camera. This also shows why three successes did not qualify a program for the size comparison.

## Decisions

- **Define success outside the program.** Use official binary results. Missing rows, timeouts and exceptions stay in the scheduled denominator. Count returned episodes separately. A plausible reach or partial alignment earns no credit.
- **Keep development narrow.** Use only clean seed 0. Small pilots use the first layouts and fewer parallel environments. The 20-layout confirmation panel reuses those layouts. A repeat tests stability and adds no independent examples. In this round, all random variants and both other seeds stayed sealed until handoff.
- **Separate behavior and size.** Test a physical or perceptual hypothesis. Inspect post-action RGB. Pin the behavior before compacting it. Compare the programs on the same computer, frame for frame, including queue boundaries, termination and all float64 command bytes. Replay tests decisions on observed states. A fresh 20-layout run tests their consequences.
- **Charge the delivered source.** Count every UTF-8 byte of the standalone program, including imports, constants, comments and specialized branches. A readable source and compact build represent alternative forms of one policy. Any decisions in the wrapper would also count. Exclude generic transport and packaging only. For an alternate accounting, the two Python adapters total 5,982 bytes, and the integrity checker adds 1,032. Counting all Python files in the deployed directory would give 67,239 bytes. The camera program itself is 60,225 bytes. A separate readable copy and the offline build tools are never imported by the deployed program.
- **Keep ordinary evaluation.** Preserve the [official launcher](https://robodojo-benchmark.com/doc/usage/quick-evaluation/) and native camera timing. The laptop task renders every five physics steps and the others every ten. Official clean confirmation uses ten environments. The number of concurrent simulator processes on the host can vary for throughput.

## How a frame becomes a motion

Intersect calibrated camera rays with a candidate height to get metric coordinates. For a block, the apparent width includes a visible side face. Discount that side before estimating the center. For a circular opening, rectify the table and look for radial edges. A rim is also a candidate number pad. The instruction and physical scale determine which interpretation is useful.

A closed-form inverse of the X5 linkage turns a point, pinch bearing and opening into six joint angles and a finger command per arm. The program remembers its own targets and observes new RGB when the queue empties. Some motions run open loop between observations. A trace collected during motion is evidence for development only unless the controller actually uses the new frame to change the next command. Each lane starts with private memory and has no access to joint readings, privileged poses, another episode or the evaluation result.

## How the size experiment works

1. **Expand.** Write readable code and test the complete task panel. Prioritize failures shared across scenes, including reach limits, lost grips and incomplete detection. Keep unsuccessful attempts in the development history. Defer size-only changes until the whole suite is competitive.
2. **Consolidate algorithms.** Identify repeated geometry, perception and manipulation in the successful controllers. Replace one repetition at a time. A behavior change returns to the first phase. Record algorithmic byte savings separately.
3. **Compact the source.** Only after consolidation, apply the source compactor. Report its additional savings against the consolidated policy. The compactor and build scripts run offline. The result must run independently.

A compression checkpoint requires identical local command streams on recorded clean RGB and a live 20-layout comparison across all 12 tasks. A command hash on a different CPU or in an earlier program is insufficient. Log any difference in live outcomes even when CPU replay agrees.

For the size curve, compare one complete 12-task run per point, with one source digest and 20 scheduled episodes per task. A point is dominated if another run costs no more bytes and achieves at least its score, with at least one strict improvement. Alternative runs at the same bytes remain visible. Keep the raw history so that physics instability and selection on reused layouts are apparent. Never form a point by taking each task's best individual run.

## Where the savings came from

The [source browser](reuse.html) shows every readable definition and the tasks that entered it. We monitored entry into Python functions on fixed camera recordings. We counted each function or method once, including its nested definitions, comments and indentation. We also report the bytes outside the measured spans. A definition that only one task entered in our archive may still support other cases.

| Readable source | Used by two or more tasks | Used by one task | No observed entry | Outside definitions |
|---|---:|---:|---:|---:|
| Expanded | 20 routines · 14,473 B | 100 · 130,863 B | 3 · 2,635 B | 460 B |
| Consolidated | 43 routines · 16,186 B | 106 · 125,106 B | 2 · 1,403 B | 488 B |

The count of shared routines more than doubled, partly because we split larger routines into smaller ones. The fraction of the readable source in those definitions rose from 9.8% to 11.3%. We still spent 76,658 bytes on definitions seen only in packing, sweeping or mug hanging. Cross-task use tells us where to look for repetition. It does not measure how much a routine contributed to success.

The 5,248-byte reduction in readable source includes the removal of an unused 1,105-byte detector. The rest combines shared algorithms with changes to the code that calls them. To control for comments and identifier lengths we separately ran the same compactor on both readable programs. It produced 63,345 bytes before consolidation and 60,225 after it. The difference is 3,120 bytes, or 4.93% of the first compact build. The 63,345-byte control passed fixed-input replay only. We give it no simulator score or frontier point. The two ways of counting consolidation savings overlap and must not be added.

## What the compactor does

The [offline compactor](../tools/tight.py) takes the [consolidated source](../reference/consolidated.py). It shortens private identifiers, keeps public input names intact, binds common literals and library operations to short names and abbreviates repeated built-in list and NumPy method calls. It preserves the order of arithmetic and camera queries. It removes documentation and unnecessary whitespace. Every abbreviation and constant in the resulting file counts. The file runs without a decoder, code generator or name map.

This build assumes fixed imports and builtins, the reviewed arm class, no reflection and no mutation of library bindings. It checks the expanded syntax tree after inverting the substitutions. Python name lookup and numerical behavior still need runtime checks. The [journal](journal.md) records why. Compare against a fresh exact replay whenever the program changes.
