# Design journal

> **First development round.** This page describes the 60,225-byte program through Full 09. See the [current scorecard](scorecard.md), [later design choices](choices.md) and [earlier independent evaluation](heldout.md).

The acceptance unit is the full policy. An entry for an individual task or small pilot describes an experiment, even when every attempted layout succeeds. All layout counts below refer to clean seed 0. See [the design notes](research.md) for the rules and [the results](results.md) for the scored checkpoints.

## Start with no controller

A 58-byte function returned no commands. The survey requested two layouts for each of the twelve tasks. The official simulator returned 22 results and no successes. The packing process failed during CUDA graph capture before either layout. Its two missing rows count as failures. A retry is a separate allocation. No interaction data, policy code or solutions were carried in from earlier studies.

The grippers obscure nearby objects. Instead of painting over them or using segmentation from the simulator, move both arms apart and request another image. The 4,918-byte view probe also included the first geometric planner. All 36 layouts returned a cleared view and zero successes, as expected. The new images exposed the objects needed for the first grasp tests.

## A shared pickup

The controller plans the approach, pinch, lift, traverse, release and retreat before it closes the hand. A simple tip model rejected 25 of 252 nominal tabletop cases in a CPU geometry check. With the revised guard the other 227 paths kept the predicted pads above the surface. This checks geometry only. A separate image test found that a top-face detector missed two of the three smaller blocks on one table. Projecting the whole silhouette and subtracting the visible side extent recovered three candidates in each of the three pilot scenes.

The 9,038-byte program used the same motion for the three blocks and the near walls of three bowls. The first pilot solved all three block layouts and zero bowl layouts. In the bowl traces the arm made the trip but the vessels stayed separate. The next trial widened the approach, moved outward on the rim and tightened the grip before changing the motion planner.

## First expansion

The 19,081-byte trial shares a camera model, kinematics, jaw command, object mask and motion interpolation. Number pieces and dolls both become an ordered list of grasps and a row of target positions. Number order comes from holes and contour notches. Doll order comes from width transverse to the viewing ray. The three pilot scenes contain no visible 4, 6 or 9. Correct reads of the thirteen visible digits leave those cases untested.

A shirt's armpit notches give a local coordinate system for a two-hand fold. A T's center of area points toward its crossbar. A bottle can be tilted by estimating the neck and the mouth of a nearby cup. These hypotheses produce concrete tests of grasp retention, re-observation and control timing. A path that fits the robot kinematics may still be too long for the task.

## Check what survived 20 layouts

The 9,038-byte program's three block successes became 10/20. Bowls stayed at 0/20. With a wider approach and a closer pinch, the 19,081-byte program reached 13/20 bowls. Its other scores in that batch were 11/20 blocks, 14/20 Push T, 7/20 numbers and 1/20 dolls. A 3/3 number pilot was a poor guide to the range of digit shapes.

A transfer across the entire table sometimes asked one arm to move beyond reach. Put the item down in shared reach, withdraw the arm, find the item again and use the other hand. A second attempt at a dropped stack item uses the same observation after release. At 21,675 bytes, this trial achieved 5/20 dolls, 11/20 blocks and 14/20 bowls. One block layout changed from success to failure and another changed in the opposite direction. Equal totals can hide changed outcomes.

The first pouring controller overshot the opening and scored 0/20. Shorten its return path and move the bottle upstream of the cup as the liquid starts to fall. For cloth, fold the sleeves across in sequence before lifting the hem. The first isolated folding result was 3/20. The 21,787-byte trial scored 11/20 on pouring and 18/20 on folding. There were also two failed launches. A folding client stalled in CUDA graph capture before the 20-episode batch, and a pouring client failed startup on a three-layout pilot. Both remain in the ledger, with missing layouts counted as failures.

## Why add a one-frame survey?

A controller can end after spreading its arms and returning home. The total is then 24 command rows. On the first full run this happened in 9 of 20 doll layouts and 6 of 20 block layouts. Repeating three successful layouts cannot diagnose those misses. The survey stores one arm-cleared head-camera RGB image per clean practice layout. The probe performs no manipulation and can earn no credit toward a candidate's score.

Full RGB feedback remains available during control. We keep small recordings for contact diagnosis. Images at queue boundaries are samples. A movie assembled from them cannot show an impact that happened between requests. All score confirmations run without capture. We count every attempted layout even when the simulator fails.

## Coordinating both arms

The first box controller identified a shoe, a small vehicle, a hammer and a toothbrush by their silhouettes. A transfer across the center displaced some loads before the other arm arrived. Reacquiring the outline after setting down a load and slowing its travel changed the box pilot from 1/3 to 2/3. Neither version solved a sweep pilot. The brush left blocks outside the lip even when the commanded tool paths overlapped.

The first laptop pilot shut three lids, then the hand pushed or flipped the machine off its support. The next hypothesis was to pull the rear edge forward and measure the front overhang in a new image before inserting a finger underneath. During the first large run PhysX reported a collision stack overflow at step 260, followed by a fatal GPU context error. We terminated only that crashed client. Another allocation with the identical policy on an isolated GPU returned 0/20 without that failure. The isolated run cannot tell us whether parallel execution caused the error.

## Perception after the full run

The first full panel used one 50,225-byte source. It received 84 successes in 240 scheduled episodes. A toast reset replaced a scheduled layout in addition to the laptop crash. Only 219 layouts had matching receipts. We give the remaining 21 zero credit and keep this point off the frontier.

We collected one clear view for each of the 240 clean practice layouts. The original contour reader missed 12 of the 87 visible number pieces and misread another 14. The revised reader distinguishes holes, stroke endings and notches in an oriented outline. It agreed with visual inspection on all 87. The manipulation score rose from 7/20 in the first full run to 16/20 in a separate 74,799-byte trial. Seeing the right numeral is only one part of the task.

Block detection now looks for four sides at the apparent size of a cube. A texture that blends into the wood can still have straight boundaries. The planner checks whether either arm can reach the whole stack without leaning too far. If both would tilt, it starts a new tower in shared reach. For bowls, the transverse span and far edge of the silhouette can locate the rim when a circular fit is unreliable. The 83,105-byte trial produced 20/20 blocks and 19/20 bowls. These are two task scores from a subset. They cannot be combined with numbers from another program to claim a suite result.

## Contact is the next bottleneck

In the brush experiment the left hand presents the broom to the right via a clear patch of tabletop. The right hand reacquires the shaft from RGB. We estimate the offset between the grasp and working face, then move the brush and pan together near the lip. Looking for blocks still above the lip and adding corrective strokes gave 3/3 with three parallel environments. The identical program gave 2/20 with ten environments. The first three scheduled outcomes in the larger run were all failures. That disagreement calls for replaying those layouts with the same parallelism. It does not establish the cause.

The mug program obtains two views of the handle from different wrist orientations. A candidate opening must agree across the views to replace the nominal grip-to-handle offset. The first complete three-mug rack appeared in one of three pilot recordings. A picture of one hung mug cannot earn partial credit. For the laptop, the physical sequence matters in the same way. In one pilot we saw three closed screens, two failed transfers and displaced headphones. No layout passed.

Each contact recording contains actual head-camera observations only. A temporary practice recorder can keep up to three preselected lanes during a native ten-environment batch. It changes only which observations are written. The policy never sees the recording choice. We keep the task settings, scores and trace-free confirmations independent of the recorder.

## What happens after the last placement

Some doll recordings appeared sorted yet produced no successes. To separate waiting from moving back to the start pose, we replayed the same ten clean layouts three ways. Stopping after placement gave 0/10. Returning the arms home gave 4/10. Holding the arms still for the same twelve extra commands gave 0/10. On three saved recordings, CPU playback verified 2,122 common action rows before the tails diverged. In live runs even the early images varied, so the comparison measures the effect of the policy change under simulation variability. It cannot identify the evaluator's internal rule.

We tried the same change after pressing the toaster lever. The three-layout pilot improved from 0/3 to 2/3. In the remaining case the bread had to change hands before insertion. We are testing the two interventions separately so that a better grip cannot be mistaken for the effect of the final motion.

## Second complete program

The second program contained 95,994 bytes. All 240 scheduled clean layouts returned, with 123 successes (51.25%). It used the home motion for dolls and still omitted it on toast. Blocks reached 20/20, clothes 19/20 and pushing 18/20. Only two racks of mugs passed. The laptop and toaster both scored zero. For laptop storage we used a separate GPU and kept the official ten environments. The raw per-task counts and immutable digests are in the trial ledger. The program gained 39 successes for 45,769 additional bytes relative to the first panel with missing results. Since both coverage and code changed, that difference alone cannot establish a scaling law.

## What the camera revealed in the second group

Ten simultaneous environments reset once during a 20-episode run. Recording only the first three lanes always missed the second group of ten. The diagnostic adapter can now record up to three preselected positions in either group. It keeps the recording positions outside the policy. A video frame represents a visit to the policy, which can be many simulation steps after the previous visit. We retain the raw RGB digests and the step counts alongside the clips.

In two unsuccessful rack scenes two mugs remained suspended, but the third mug had moved before its pickup. In a packing scene the box tipped during the first approach. In one toaster scene both slots appeared occupied and the lever showed no visible displacement. We tested pickup clearance, carrying height and lever reach separately.

## Clearance before and after a grasp

A higher carry for tall, narrow figures improved the first group from five successes to seven. The trace-free 20-layout check returned 15 sorted rows, up from six on Full 02. On another layout the largest piece tipped during a switch between hands. Intersecting the proposed handoff footprint with the previously placed row gave a negative clearance of 17 mm. Another reachable patch gave about 44 mm of estimated clearance. Moving there changed that failure to a success in a ten-layout diagnostic run. The run still scored seven, illustrating why we keep the full return vector.

In some videos the skinny tools turned as they fell into a box. We lowered the release when the pads could fit past the rim and kept the release high for crowded paths. The ten-layout result rose from four to eight. A blue piece in a sweep video sat at the lip when the pan was set down. Attempts to steer corner strokes and clear the brush changed which layouts passed, with only two of ten passing Grip D.

We tried turning the digits upright in the air. That gave 15/20, against 16/20 in the previous practice run. In three failed recordings the digits had been approached in the correct order. Two pieces remained near their sources, and a two landed off center. We dropped the rotation and tested a final visual check for an unplaced digit. The proposed retry requires both the original shape identity and an unoccupied destination.

On toast, returning home improved a three-layout test to two successes, but the full clean repeat was just 4/20. A steering correction in the pouring arc also failed to improve the initial ten. Reducing sideways compensation near the rim instead gave nine successes in ten. These were development choices pending a combined confirmation.

## Repeated attempts and adverse examples

The three attempts in a short pilot test whether a plan can work at all. They cover a narrow range of poses. In the first group of ten packing layouts, the higher clearance policy put everything away seven times. The second group passed three times. The camera showed a hammer still near its starting position and a tool partly hidden by the box. We kept those failures in the score and used the video to decide where to try a second grasp.

In the digit task, the final check changed two misses without improving the panel. Three other failed attempts looked almost complete. In one of them the blue seven and three had twisted. We tested a slower loaded motion separately. On the same run three recordings of unsuccessful doll layouts showed a large change in the color of the wood. With a fixed foreground rule the resulting pose errors could be larger than the workspace. After detecting an excess of yellow pixels in the work surface, we excluded the warm background and recovered five candidate figures in all three views. These checks establish detection and identity counts, leaving physical performance for the next panel.

A small change in the pouring arc gave ten successes on the first ten layouts in Near A. The score for the same ten can change between runs. Repeating a trial without collecting a second independent panel measures sensitivity to the rendering and physical simulation.

## Two stands and a toaster

For the laptop task, three sampled transfers looked complete on the camera. The official task still returned zero in ten. We compared resting after retracting the arms, facing the other side of the computer toward the camera, and standing it on the shorter edge. Each of those runs also returned zero. These experiments exclude several simple explanations. They leave the exact failed condition unresolved. The code has no internal success indicator.

On one white toaster both slots appeared occupied. Tracking the lever against the dark channel showed that it moved part of the way down before losing contact. From the finger collision mesh, the lowest corner extends about 5.3 mm farther toward the toaster than the nominal tool point at this wrist pitch. The foremost point extends about 12.3 mm. Moving the tool toward the housing by 5 mm should let the lowest corner press closer to the center of the lever. The geometric estimate does not establish successful contact.

## Third complete program

Full 03 returned 152 successes in 240 scheduled episodes (63.33%) at 126,760 source bytes. Every scheduled result was present. Against Full 02 the program turned 41 earlier misses into successes and lost 12 previous successes. The net change was 29 successes for 30,766 bytes, with an absolute gain of 12.08 percentage points. Folding decreased from 19/20 to 17/20 even though its algorithm was unchanged. Eleven tasks had at least one success. Laptop storage remained at zero.

The next diagnostic run returned 18 sorted rows compared with 13 in Full 03, with unchanged ordering and manipulation code. A local chord test for partially touching outlines then returned 18 sorted rows again. It traded a win for a loss. We retain per-layout comparisons even when totals match. The camera can show how well a proposed cut separates two figures but cannot predict how a narrow figure will land after the arm touches it.

A different orientation during laptop insertion caused a simulator error during the second group of ten in Calm A. An invalid transform preceded a fatal GPU context error. We stopped the hung evaluation client after checking its command and preserved the two completed tasks. All ten missing results count as failures. No replacement episodes were requested. The subsequent attempt using both hands gives the hinge to the second hand, allowing the front edge to descend into the stand first.

## Diagnosing a wrong heading and a missing target

A T-shaped piece appeared to cover its marking at the end of a failed push. The rectangular fit estimated an error under 1 mm and no heading error. The visible stem of the target still extended to one side. Projecting a metric cap and stem onto the initial image and measuring Dice overlap with the local gray mask gave 0.766 for the rectangular estimate and 0.915 for the full shape fit. We tried fitting the complete T first on every view.

In two pour recordings the arms moved aside, then returned home immediately. The bottle was located correctly. Although the rim of the target cup was detected, the silhouette ended prematurely where the cup carried a logo. Searching for a sustained run of background recovered candidate heights of 79.2 and 67.6 mm. On the same CPU the other 30 checked action plans were identical. The fallback can bridge a narrow gap to a neighboring object. Clutter is a risk to test only in independent evaluation.

## Passing a closed laptop between the arms

The grip that closes the lid also affects which edge can enter a narrow stand. Closing the hinge faster while keeping the original single-hand insertion produced zero successes in ten attempts (Flip control). In Flip A the left hand grasped the front edge and brought the laptop toward the middle of the table. The other hand received the hinge. This kept the front edge free to go in first. Four of ten attempts passed. The longer repeat (Flip B) passed four of twenty. Two of its three sampled headbands slipped around the post. Removing an 8 mm offset along the rails yielded two successes in ten (Line A). We retained the offset pending a full comparison.

Fixed RGB replay records what each policy does when shown the same pictures, even if those pictures were collected by an earlier version. For the changes between the third and fourth full programs, we compared 421 recordings containing 13,648 images. Decisions changed on 185 recordings. All 54 recordings of blocks, bowls and cloth yielded identical decisions between the two versions. Only 38 of the 421 recordings ended exactly with both versions and the original recorder. The others provide comparisons up to the end of the available observations or the earlier decision to stop. Fresh physics runs measure whether the differences matter.

## Contact with a short lever

The white toaster had a shorter visible lever. Three sampled attempts on the short lever failed. The lever stayed down in one clip and showed little movement in two. Merely moving the press toward the case can let a different corner of the finger contact the housing. We used the finger mesh and a vertical channel seen in several camera images to test whether a more inclined contact could reach the tab without going through the case. We treated the lower end of the visible channel as a stopping point, then moved away horizontally before lifting. The channel position comes from monocular estimates. These estimates cannot identify the cause of an invalid physics transform.

## Fourth program and an incomplete panel

The same 138,729-byte program ran across all twelve tasks. The official launcher returned 240 results and 238 matched the scheduled layouts. After an invalid transform in environment 7, the toaster results contained layouts 20 and 21 and omitted 7 and 10. Both omitted layouts count as failures. Neither substitute enters the score. We retain the 171/240 (71.25%) observation in the history and exclude it from the frontier of complete runs.

On the 238 matched scenes there were 31 gains and 11 losses relative to Full 03. One missing layout had previously passed. The complete scheduled comparison, including failures for missing layouts, therefore has 31 gains and 12 losses. Laptop storage reached eight, the largest single improvement. Every task now had at least one success. Folds changed on four layouts, returning 17 correct folds again. The unchanged folding controller and exact CPU replay on old fold recordings make the simulator's variability important to quantify.

## What additional videos showed

The native evaluator also produces video. We inspected only head-camera footage of a few clean development episodes. These video files are lossy and sampled differently from the controller's uncompressed input, so they are diagnostic evidence only. They cannot certify exact command parity. The official runs have policy tracing disabled. The two recordings serve complementary purposes.

In two mug attempts, the arms moved aside and went straight home. In a third the rack held fewer than three mugs. Ghosts of the arms overlapped parts of the table in the first exposed view. Running the old program on a repeated frame from each of the three videos gave zero, two and zero planned grasps. A second rack search used the geometric agreement of the two tiers of pegs. A second cup search required rim evidence. Together they gave three planned grasps on each of those frames and left commands unchanged in 23 still-image and 21 recorded checks. One handle bearing still differed by over a radian from the corresponding survey. Three planned grasps do not imply three hanging mugs.

In the box videos a hammer remained after repeated grasps of a narrow shaft. We tried a confirmed retry on the wide head of the tool, accounting for the offset when releasing it. The headset release changed which layouts worked. It also illustrated sampling risk in the parallel packing pilot. Ten initial boxes passed, then only three of the next ten.

In Latch B the short lever ended lower in each of three recordings, but no sampled episode passed. At least one recording showed the second handoff continuing with no slice between the pads. We tested selecting the other exposed end of the rack when the color support at a proposed finger exceeded support at the grasp center. This alternative uses the same projected clearance test for direct and two-hand lifts.

## Testing small changes on the weaker tasks

In Ends A, two previously empty second grasps now carried bread and both recorded layouts passed. The overall result went from four to six in ten. One other recording showed two golden strips and a partially depressed lever. In one earlier success the other golden strip was invisible from the camera. Bread-colored pixels near a slot are therefore insufficient to infer a correct insertion.

Before the fifth panel we compared the programs on 472 recordings, covering 16,182 camera images and 15,499 common calls. There were 117 recordings with changed commands and none in the 197 recordings for the other seven tasks. In the later diagnostic pilot, Tier A, thirteen boxes, nine sweeps and seven racks passed in twenty attempts each. All three sampled mug layouts now attempted three transfers. All three still missed the official result. Additional images during insertion showed that a finger mount frequently obscured the opening.

On the laptop we moved the second grasp 9 mm closer to the center. Fulcrum A got eight in twenty, compared with nine in Arch A. We dropped this change before running the full panel. A second diagnosis used the apparent lower edge of the vertical lid near the stand. Swing and camera timing complicate this estimate. We tested a 6 mm transverse adjustment on the original grip. In a same-machine comparison, 63 of 80 laptop recordings changed, and all 410 other recordings on the archive gave the same commands.

A retry after a failed handoff should check the original pickup site when the handoff location looks empty. If the object reached the handoff, the receiving arm should look for it where the first arm set it down. In the box pilot the new first rule produced one extra pickup. A second change to the final retraction removed two stationary samples when the retries would otherwise run over the step budget. This gave another rolled car a second chance, with no remaining time for further recovery. In a separate sweep pilot we tested whether a shallow row just inside the dustpan mouth still needed a push. We retained an exposed cluster's priority over this extra stroke.

## Fifth program and the limits of a single comparison

Full 05 was 148,431 bytes and achieved 175/240 (72.92%). All scheduled layouts returned. The increase of four successes over Full 04 masks 25 gains and 21 losses. Two gains were on the missing layouts from Full 04. Toast improved from 5 to 12, including both of those layouts. Mug hanging dropped from 8 to 4. The unmodified folding routine went from 17 to 14. Repeating clean seed 0 measures variation under one panel. It gives no further evidence about new objects.

We examined the original camera videos from three missed mug placements and three missed laptop attempts. The mug on the left peg can hide the tip of the lower right peg, and a cup near the base can look suspended in a single image. All three laptops came to rest at an angle against the rails. Only one headset stayed on its support. A transverse correction kept all three sampled laptops upright at release in Rail A. Only one of the three attempts passed, and the total stayed at 4/10 with one gain and one loss.

We checked handle opening bearings in two views while the gripper carried a cup. In two tapered mugs, a change to the way we accepted rim evidence reduced apparent center error. Shifting the camera timing by one command reversed one of these improvements. Most recordings had exactly the same proposed movements. The diagnostic result can only justify a live test.

We then tested a shared hypothesis for the rack and headset support. When a heavy object hangs from one side of a grip, it can swing as the wrist approaches a post. Slowing this segment reduced the median peak commanded travel from 9.24 to 7.54 mm per command for 45 mug approaches and from 11.96 to 7.98 mm for 12 headset approaches. The longest plans in replay ran for 792 and 793 commands out of 800. These estimates describe commanded motion reconstructed from kinematics. The robot has no observation of its actual joints.

An earlier isolated test of the lever on the short white toaster stalled before the simulator reset. We stopped its client, retained all ten failures in the ledger and charged the allocation. The full comparison continued independently.

## How we chose the final expansion

We checked whether the two rack detectors disagreed enough to explain a miss. On the twenty parked survey views, we compared the three predicted support tips from the normal detector with the same tips inferred from the two side tiers. Of the sixty comparisons, 57 differed by under 3 mm. The median discrepancy was 1.21 mm and the largest was 7.00 mm. Both methods use the same camera model and can share a bias. This comparison gives no ground-truth pose accuracy.

The smaller correction to the mug opening passed four of ten. The extra box recovery passed eleven of twenty and the extra pan stroke six of twenty. The car was still outside the box in both targeted examples. A colored piece still lay outside the lip after the extra stroke. We dropped both changes. We required ten of twenty combined for slowing the support approaches, with at least four of ten on each task. Three mug racks and six laptop setups passed. We therefore did not adopt that change or the associated rail and mug offsets. This was a screening rule on familiar examples. It does not establish that a slower approach would be harmful.

The deeper lever stroke tied the previous seven passes in ten. We returned to the exact 148,431 bytes from the fifth full panel for the unchanged repeat. This closed expansion. The ten-episode comparisons are screens, separate from the 20-layout confirmations.

## Consolidation and falsification

We combined contour extraction, color conversion, region filtering, table projection, fitting of circles and rectangles, sampling grids and arm coordination. The same circle proposal now carries both a pixel center and a radius on a requested plane. The bowl, pad, pouring vessel and mug routines use it in different ways. The motion code shares single-arm and two-arm path execution and splits motion into camera intervals without changing their lengths. The two inverse kinematics routines still differ in their reach tests, tool orientation and numerical operations. We left them separate.

Two intermediate rewrites failed on the CPU.

- An integer quarter-turn turned a floating negative zero into positive zero. The bearing of an axis then wrapped differently. Ten packing recordings differed by tiny amounts. Using a floating quarter-turn kept the original sign.
- The circle fit reused its input plane height as a coefficient in the fit. That changed 56 of 240 opening plans and 143 of 511 recorded prefixes or episodes. A separate height argument fixed it.

Neither intermediate version went to the simulator. These failures explain why we compare the complete bytes of the commands and the end flag, even when two intended paths seem visually identical.

In P05 and P06, the same program scored 175 of 240 twice. It won both times on 159 layouts and missed both times on 49. Sixteen wins changed to misses and sixteen misses changed to wins. The individual outcomes make a second comparison necessary even when aggregate scores match.

## What counts as a successful compression

Before running a compact source in the simulator, we selected the smallest build that passed exact replay, compiled without a loader and could be reconstructed directly from the readable policy. We plan to report its first full run as the primary score and repeat that exact build once if the remaining budget permits. A repeat is a check on variability, with every layout reported. Averaging task maxima or choosing the luckier run would exaggerate performance. We compare changes against the repeated expansion and report both directions of change, without claiming statistical equivalence.

The compactor first failed on class-level name lookup. An earlier method shadowed the alias for the default arm argument of a later method. That changed 80 opening plans. We reserved every name referenced by a method default before shortening attributes. The build now checks the inverse name map and expands the abbreviations back to the canonical input syntax tree. The canonicalization groups pure imports, removes documentation and spells an explicit return of None as a bare return. Replay and a separate regression test still check runtime name lookup.

We ran several CPU screens before paying for the full compact run. The first 62,504-byte spelling failed on 80 opening plans. Fixing the name collision cost zero additional bytes. Builds of 61,363 and 60,294 bytes also passed the opening checks. The selected 60,225-byte version then passed both the full recorded input comparison and the opening checks. Intermediate sizes have no simulator scores. The study archive keeps the rejected local builds and their diagnostics outside the runnable package.

## Keep queues attached to the right camera

The simulator-side adapter assembled a sparse array of camera observations. The server visited its occupied slots in ascending order. If the caller supplied an unsorted set of active indices, the adapter could assign the replies in a different order. In a CPU transport test, each of three active environments received a distinct number of commands. The original adapter passed only the ascending permutation. Sorting the initial active list passed all six permutations. Later queues preserve that order when an episode ends. The test uses a stub policy and makes no benchmark measurements.

We have no evidence that earlier official jobs actually supplied an unsorted order. We made this correction in the adapter, separately from the two compression steps. For the compact candidate, we also check all file hashes against the submitted manifest in the isolated simulator working directory. The transport still sends only the head image and instruction into each private policy stream. The program never receives a lane index.

## The compact run and its repeat

The 60,225-byte program scored 179/240 (74.58%) on its preselected run and 172/240 (71.67%) on an unchanged repeat. The expanded and compact source differed by 88,206 bytes. Against P05 the first compact run picked up 20 wins and lost 16. Across the two compact runs, 33 layouts changed outcome. Toast alone went from 12 to 8 wins. The repeat also gained two wins each in sweeping and laptop storage. We retained P08 as the primary measurement and counted every result.

We stopped after the repeated panel. The series of ten-layout screens had stopped identifying reliable aggregate improvements, and the remaining compute could not cover another full confirmation. At the end of this round all held-out layouts were sealed. The [results](results.md) include both compact scores, matched comparisons and every scheduled layout in the aggregate.
