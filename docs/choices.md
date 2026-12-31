# Which decisions are actually shared?

[Interactive choice map](primitives.html) · [Scores and sizes](scorecard.md) · [Reproduction](compute.md)

The most convincing examples in [the readable policy](../reference/final.py) are choosing a place within both arms' reach and smoothing motion when either gripper closes. Taking out either choice changes commands on several instructions. Several other plausible examples disappear under the same test.

[Jiayi Weng's experiments and reproduction appendix](https://trinkle23897.github.io/beating-neural-nets/) motivated the alternating cycle of trying rules, inspecting failures and charging code size. The question here is whether one program can share *decisions* across tasks and retain competence as objects and clutter change. A large fraction of calls into common functions would be weak evidence. A substantial randomized score from a short RGB program would be much stronger. [The previous freeze](heldout.md) fell far short on that test. This freeze has clean practice evidence only.

## What the program knows

Each observation is an unsigned 480 × 640 RGB image and the official instruction. The program reads the instruction at reset and parks both arms to clear the view. It picks a routine from that wording and uses the next image to locate the objects. For a known height, it intersects camera rays with a plane. When the required height is unknown, the routines make shape assumptions or obtain an additional view. Each episode has its own generator. It can retain images, geometric estimates, decisions and prior joint targets for later corrections. It has no measured joints, grip sensors or contact forces.

The controller emits absolute targets for the two six-joint arms and their two grippers. A queue executes without visual intervention. Emptying the queue requests a new image. A generator can ignore that image while finishing a planned motion. Feedback is selective. For example, stacking checks for an object still at the pickup location. Mug handling compares two views before aiming a handle at a peg. A failed inverse kinematics solution or a release that would exceed a command limit can invalidate a proposed movement before it is sent.

The [adapter](../official/RGBCode/deploy.py) knows which environments need commands. [The server](../official/RGBCode/model.py) holds independent memories. Neither passes an index, task ID, success flag, reward, depth or simulator observation beyond the two permitted fields. The state unpacker converts **outgoing** joint targets to the simulator's command structure. The policy makes no file or network calls. It contains specialized paths, thresholds and object dimensions, all charged to its byte count.

## When does a later image reach the controller's vision routines?

The simulator supplies a frame whenever the action queue runs out. The policy can return a preplanned chunk without looking at that frame. We counted evidence of fresh pixel use on the same 511 recordings as the reuse analysis.

The reset call parks the arms. Of 511 histories, 489 reached the next call, and all 489 passed its image to a monitored operation. We then counted **only calls from the third onward**. Of 488 histories reaching that point, 286 passed a later frame or part of it directly to OpenCV. Including selected NumPy methods raised that count to **374 of 488**. We detected reads in 1,459 of 16,269 later calls. Many calls just continue a long movement.

| Task | Histories | Third call reached | Later OpenCV | Either method | Later calls | Calls with reads |
|---|---:|---:|---:|---:|---:|---:|
| `arrange_largest_number` | 32 | 30 | 0 | 0 | 584 | 0 |
| `fold_clothes` | 23 | 21 | 18 | 18 | 276 | 18 |
| `hang_mugs` | 65 | 63 | 59 | 59 | 1612 | 512 |
| `make_toast` | 53 | 51 | 0 | 48 | 1803 | 133 |
| `pack_objects_into_box` | 54 | 54 | 51 | 51 | 1726 | 280 |
| `pour_liquid_into_cup` | 29 | 27 | 0 | 0 | 208 | 0 |
| `push_T` | 17 | 15 | 12 | 12 | 86 | 12 |
| `sort_nesting_dolls_by_size` | 59 | 56 | 29 | 29 | 1755 | 39 |
| `stack_blocks` | 11 | 9 | 6 | 6 | 69 | 12 |
| `stack_bowls` | 26 | 24 | 21 | 21 | 218 | 42 |
| `store_laptop_and_headphones` | 86 | 84 | 40 | 80 | 6462 | 198 |
| `sweep_blocks` | 56 | 54 | 50 | 50 | 1470 | 213 |
| **Total** | 511 | 488 | 286 | 374 | 16269 | 1459 |

“Later OpenCV” and “Either method” count recordings with at least one detection. “Either method” includes OpenCV and NumPy. For each callback the [probe](../tools/feedback.py) checked whether a source array shared memory with that call's RGB, including crops. It monitored named OpenCV inputs and selected NumPy methods, including array conversions and reductions. The compact source sometimes calls a bound method through a function accepting variable arguments. A first diagnostic missed those calls. The [regression test](../tests/test_feedback.py) checks both spellings. The final probe saw identical sets of monitored operations on every call and exactly matched the original digest of 311,206 joint rows.

We detected later reads on ten of the twelve tasks. No such read appeared for the digit or pouring histories. OpenCV alone missed the toast correction. The code crops the image and uses NumPy to compare the color channels of the crust before extracting contours. By then the mask no longer shares the original frame's storage. Even the combined count misses some indexing and arithmetic, as well as images inspected only on a future call. It is a lower bound on same-call access to pixels. Reading pixels cannot establish that they changed the motion. These [counts](feedback.json) depend on recording length and which task was being diagnosed.

## A direct test of reuse

We changed one decision at a time in memory and compared the commands on the same clean RGB inputs. For each recording, the comparison stops at the first change in queue length, end flag or float64 target bytes. The reference digest must match the previous unmodified replay. Parenthesizing a condition is a negative control. No modified commands go back into the simulator.

| Test | Tasks with changes / reached | Histories changed | Histories entered | Openings changed / 240 |
|---|---:|---:|---:|---:|
| Parentheses only | 0/12 | 0 | 511 | 0 |
| First scale hypothesis only | 0/3 | 0 | 90 | 0 |
| Ignore footprint | 0/3 | 0 | 90 | 2 |
| First site within the reach bound | 4/4 | 82 | 98 | 7 |
| Remove pad clearance guard | 1/5 | 6 | 174 | 0 |
| No optional unloaded half-turn | 1/5 | 21 | 174 | 10 |
| First arm only | 0/4 | 0 | 120 | 0 |
| No smoothing | 12/12 | 480 | 511 | 192 |

The first denominator is the number of task families that entered the relevant function. The history count includes repeated practice and partial recordings of unequal length. A separate survey gives each task 20 distinct opening views. It compares the initial clearing movement and just the first outgoing queue after that movement. A later correction can change a history while leaving that opening queue identical. Both panels reuse clean seed 0.

* **Shared placement.** `supports` proposes sites, estimates both arms' reach, subtracts occupied radii and accounts for the table edge. Towers can choose a new base. Dolls can change hands. Packing can use a handoff with an extra check on the rotated load. Restricting the generator to the first site within its approximate reach bound changed 46/53 packing, 32/41 doll, 3/3 block and 1/1 bowl histories that entered it. A proposed site can have negative clearance or fail a later reachability test. The two tower samples are small. The separate opening survey changed four bowl queues and three packing queues. This intervention removes alternatives and therefore changes the available ranking. It cannot isolate any one score term.
* **Shared motion.** If either gripper command anywhere along a path, including its starting position, falls below 0.4, a symmetric three-point average smooths the six arm joints on both sides. The previous target supplies the left neighbor, and the interior uses one quarter of the previous and next values plus half the current value. Finger commands, endpoint and number of commands stay unchanged. Removing the filter changed at least one queue on all twelve tasks. A different low-level command can affect a contact without changing the plan.
* **Partial reuse.** Five tasks entered `pick_path`. Disabling the pad height guard changed six number histories. Suppressing optional half-turns on unloaded paths changed 21 bowl histories. We left the separate loaded orientation search alone. Neither intervention altered a recorded history from a second task. Restricting `Motion.transfer` to its top-ranked hand left all 120 entered histories unchanged. That test says little about unseen poses.
* **Grouping.** `group` evaluates scale hypotheses and rejects overlapping footprints for cubes, rims and dolls. Using just the first reference scale, or removing the overlap test while still excluding the selected tuple, independently changed zero of 90 entered histories. The opening survey caught two changed block queues when we removed footprint exclusion. A check restricted to the longer recordings would have missed both. The clean layouts constrain what can be learned.

The interventions overlap. Their counts cannot be added and a changed command need not change success. See the [per-task counts](choice-scope.json) and [audit](../tools/choice_scope.py).

## Where the bytes went

We instrumented 511 fixed clean histories with CPython 3.12. A shared function is one entered under at least two distinct task families. We count each entire function once in the compact source. Nested functions belong to their enclosing definition. The module row covers imports, top-level definitions and module aliases. A separate measurement counts executable lines of the **readable** program with line events from multiple tasks. This avoids charging an entire shared function to a branch used by only one task.

| Source and compactor | Shared functions | Compact bytes in those functions | Shared lines | Outside helpers | After filtering control lines |
|---|---:|---:|---:|---:|---:|
| U02 · Tight | 50 | 8,282 | 285 | 82 | 28 |
| U03 · Tight | 52 | 8,799 | 316 | 113 | 42 |
| V02 · Spelling | 66 | 9,656 | 344 | 114 | 44 |
| W01 · Spelling | 66 | 9,749 | 348 | 114 | 44 |
| W03 · Lexicon | 66 | 9,265 | 332 | 104 | 44 |

The table uses [measured profiles](decisions.json). U03 and W01 use offline compact builds for byte accounting. Their physics runs used readable source. The helper exclusions cover routing and buffering, interpolation, geometry, kinematics, image operations and object readout. The last column further filters selected control keywords and the spans of Boolean and conditional expressions. It still includes statements like `return` and `break`. Neither count isolates all decision logic. For example, the smoother is inside the queue helper and disappears under those exclusions.

The six remaining routines with shared lines in W03 are `pick_path`, `Motion.transfer`, `group`, `supports`, `stack` and `arrange`. Together they account for 104 of 1,747 eligible lines outside helpers. After filtering control lines, the corresponding count is 44 of 1,089. The last consolidation shrank code while the latter count stayed at 44. It would be misleading to equate byte savings with more shared reasoning.

Of the 49,884 bytes, 9,265 belong to functions entered by multiple tasks, 1,685 to module code and the remaining 38,934 to functions observed under a single task. Packing, mugs and sweeping account for 8,236, 7,178 and 7,066 of those bytes. Their combined 22,480 bytes fell from 27,621 in U02. A routine classified as single-task can still be useful elsewhere on future inputs.

## Choices from live practice

These comparisons use the original official layouts. We chose candidates adaptively, often after seeing earlier results. Every pass reuses at most 20 distinct layouts per task. The counts describe what led to the choices, with no independent validation implied.

| Change | Clean evidence | Decision |
|---|---|---|
| Common object families | G01 scored 20 blocks, 18 bowls and 17 dolls out of 20 each. | Use a common scale matcher, with a size series for dolls. |
| Places in mutual reach | R03 scored 70/80, then 69/80 on four tasks. A capped clearance rule scored 63/80. | Keep the 440 mm reach constraint and rank by available margin. |
| Edge-based steering | D01 scored 27/40 toast and 19/40 storage. Moving unconditionally at eligible insertions scored 22/40 and 22/40. | The result moved in opposite directions. Retain the simpler storage correction. |
| Shorter brush lever | B12 scored 8/20, then 3/20. B09 scored 7/20, then 6/20. | Keep B09. Preserve the pan regrasp and the check for exposed blocks. |
| Mug clearance | J01, J02 and J03 each scored 15/40. J03 changed outcome on seven layouts between attempts. | Use two views for depth and the second for final clearance. Keep backup masks. |
| Box clearance | Nine path samples plus a signed separation test caught one additional modeled overlap in 39 planned handoffs. J02 scored 11/20, then 13/20 on packing. | It missed the selection targets of 12 on the first run and 26 over two. Keep the five-sample check. |
| Grip-sensitive smoothing | H06 scored 30/60 across packing, sweeping and mugs against a four-run mean of 25/60. H07 scored 26/60 on the same three in the full check. | Check all twelve tasks and a repeat before interpreting the pilot. |

The isolated H07 smoother scored 183 and 182 out of 240. Across these two checks the three pilot tasks stayed at 26/60 despite different outcomes. The complete prior controls scored 178, 173 and 175 overall. Against the 173-win V01, the first comparison gained 26 layouts and lost 16. The repeat gained 27 and lost 18. Paired resampling within each task spans −2 to +23 and −4 to +22 wins respectively. Between the two identical H07 runs, 15 layouts flipped to success and 16 flipped to failure. We retained the compact rule. Those runs do not establish a reliable improvement in physical success across tasks.

We also tried making the toast and storage detectors share more code. The combined detector grew. Keeping their separate visual tests while reusing the geometric and motion operations gave a smaller program. Using a disk at the midpoint of a mug carry produced the same number of lift activations per recording as the earlier check, ten in all. The queues matched across 83 histories, but the disk can miss off-center obstacles. We treated this as a behavior change. The box check still considers curved motion.

## Compression after selecting behavior

The last algorithmic step combines the following operations.

* Compute the direct route first. When comparing handoffs, rank staging poses by geometric score before solving the arms. Preserve tie order. Stop at the first reachable handoff that passes modeled clearance checks, falling back to direct delivery when possible. Only tight sites trigger a further rotated footprint check. In an isolated comparison on 84 recorded packing openings, this reduced inverse kinematics calls from 155,355 to 5,179. This count measures calls in initial route search. We did not measure elapsed time here.
* Build each pickup, transfer and release in a common box frame, with role-specific refinements. The [unit tests](../tests/test_final.py) compare waypoint bytes and timing on 336 combinations, as well as tied candidates and a failed detour.
* Compute wrist inspection geometry once for a mug grasp and reuse it across peg choices. On three diagnostic recordings the inspection search count fell from 88 to 22 while all 97 placement probes remained, including 88 hypothetical placements and nine replans after observation. These are operation counts. They say nothing about a new handle shape.
* Reuse a projected contact frame, filter occupied footprints cumulatively and preserve candidate order. Keep different height and recovery rules where an object or task requires them.

These operation counts come from candidate studies in the private clean archive. The [scorecard](scorecard.md) gives the separate measurement for each assembled policy. The [byte table](bytes.json) and [rebuild](../tools/byte_table.py) separate shorter algorithms from changes in source spelling. The compactor has no runtime role.

## What the command tests could miss

The first live check after consolidation fell from 187 to 172 wins. It gained 13 layouts and lost 28. A paired resample within tasks put the central 95% of differences between −27 and −3 wins per 240. The change met the predeclared 172-win floor exactly. The loss deserves scrutiny even with matching replay results.

| Contact task | Before / 20 | After / 20 | Gained | Lost | Histories replayed | Same endpoint | Matched command rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mugs | 10 | 6 | 1 | 5 | 83 | 31 | 56,672 |
| Sweeping | 9 | 4 | 1 | 6 | 83 | 28 | 65,820 |
| Packing | 11 | 10 | 2 | 3 | 84 | 12 | 81,198 |

The final two compression comparisons matched every command they generated on the compared prefixes. The histories include images produced by earlier controllers. Only 71 of 250 ended exactly when both candidates did on a complete recording. A small change in a contact can produce a different image for the next control decision. An unvisited branch could also change behavior. Trace-free physics runs cannot distinguish these possibilities from the recorded scores alone.

The [scorecard](scorecard.md) includes both subsequent checks of the compact code and all earlier full trials. We retained every scheduled attempt, including simulator failures. No clean comparison here establishes accuracy on randomized scenes.

[Reproduction](compute.md) · [Practice chart](practice.html) · [First-round journal](journal.md) · [Previous evaluation](heldout.md)
