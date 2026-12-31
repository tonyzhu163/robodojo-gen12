# Verify the frozen program

Use [the benchmark rules](../TASK.md) for the allowed observations, robot, simulator revisions and split. All commands below start in the repository root with Python managed by uv. Only the stand-alone artifact and a local package cache or access to the locked dependencies are needed for the first two sections. We used CPython 3.12.16 for the exact code builds. Other Python versions can print different expressions.

## 1. Check the artifact

```sh
unset PYTHONPYCACHEPREFIX RGB_TRACE UV_PROJECT_ENVIRONMENT VIRTUAL_ENV PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
uv sync --locked --python 3.12
shasum -a 256 -c SHA256SUMS
uv run --frozen python -B official/package_policy.py --check
uv run --frozen python -B -m unittest discover -s tests
```

The [runtime manifest](../official/freeze.json) covers all 13 files needed in the policy package. It includes dependency locks and transport. The byte objective counts all decision code, including constants and task-specific branches, in [one Python file](../official/RGBCode/policy.py). The [project checksums](../SHA256SUMS) separately cover every file in this edition except the checksum list itself. Checksums detect differing files. They do not certify who produced a result.

## 2. Rebuild the policy and the scorecard

```sh
work=$(mktemp -d)
uv run --frozen python -B tools/lexicon.py reference/final.py "$work/policy.py" \
    --passes ESPRL --map-file "$work/map.json"
cmp "$work/policy.py" official/RGBCode/policy.py
wc -c "$work/policy.py"
shasum -a 256 "$work/policy.py"
uv run --frozen python -B tools/study.py
uv run --frozen python -B tools/scorecard.py
uv run --frozen python -B tools/paired.py "Full 08" W03 --pool
uv run --frozen python -B tools/byte_table.py --study docs/study.json --rebuild
uv run --frozen python -B tools/incidents.py
uv run --frozen python -B tools/decisions.py
uv run --frozen python -B tools/choice_scope.py
uv run --frozen python -B tools/choice_map.py
uv run --frozen python -B tools/feedback.py
uv run --frozen python -B tools/wire.py
uv run --frozen python -B tools/panel.py docs/study.json "$work/practice.html"
cmp "$work/practice.html" docs/practice.html
```

Use `ESPRL` explicitly. The five passes shorten OpenCV symbols, local names, repeated import paths and redundant parentheses, then express eligible private single-return functions as lambdas. The name map serves the offline inverse check. Execution needs neither the compactor nor the map. The [byte audit](bytes.json) records all 24 builds of eight readable stages with three compactors. Some are size comparisons only. The [scorecard](scorecard.md) identifies every full physics run by source digest through the [initial](evidence.jsonl) and [continuation](study.json) ledgers.

The early three-job RGB survey retained its source revision but no separate launcher revision. Every full check has both fields. The portable checks recompute totals, missing slots, paired changes, byte counts, the observed frontier, and both interactive reports. They compare stored evidence across the command, adapter and deployment checks. They cannot reconstruct an image or prove success from the checksums. The editable source is [reference/final.py](../reference/final.py). The older pages [progress](progress.html) and [reuse](reuse.html) cover only the first development round. To rebuild its policy separately, run

```sh
uv run --frozen python -B tools/tight.py reference/consolidated.py "$work/first.py"
uv run --frozen python -B - "$work/first.py" <<'PY'
import hashlib, json, pathlib, sys
data = pathlib.Path(sys.argv[1]).read_bytes()
pin = json.loads(pathlib.Path('reference/initial-freeze.json').read_bytes())
assert len(data) == pin['policy_bytes']
assert hashlib.sha256(data).hexdigest() == pin['files']['policy.py']
PY
```

## 3. Prepare the official launcher

Set `DOJO` to an absolute path containing the pinned RoboDojo installation, its XPolicyLab checkout and the official runtime. Start with no existing `XPolicyLab/policy/RGBCode` there. The packager refuses to replace that directory. The installer creates its own uv environment. Close any inherited virtual environment and leave recording off.

```sh
unset PYTHONPYCACHEPREFIX RGB_TRACE UV_PROJECT_ENVIRONMENT VIRTUAL_ENV PYTHONPATH
uv run --frozen python -B official/package_policy.py --dojo "$DOJO"
(
    cd "$DOJO/XPolicyLab/policy/RGBCode"
    bash install.sh
    uv run --frozen --no-sync python -B verify.py rgb-c31c613c5092d263
)
(
    cd "$DOJO"
    bash scripts/robodojo.sh eval --policy-dir XPolicyLab/policy/RGBCode \
        --ckpt rgb-c31c613c5092d263 --policy-env uv --task stack_blocks \
        --action-type joint --env-cfg arx_x5 --seed 0 --eval-num 20 --dry-run
)
```

This last command checks the clean practice invocation without starting physics. It follows [RoboDojo's evaluation interface](https://robodojo-benchmark.com/doc/usage/quick-evaluation/). The full simulator also requires the pinned assets, shaders and GPU runtime. Preserve the native ten environments and task settings. The adapter accepts only RGB and the official instruction at the policy boundary. The action unpacker formats outgoing joint targets. Calls between XPolicyLab processes provide transport. The program itself performs no I/O.

### How the final practice checks ran

The private launcher pinned the source and verified package hashes before each job. Five single-GPU jobs partitioned a panel of 12 tasks. Each worker invoked the official launcher for one task with 20 clean seed-0 episodes. No traces were requested. Jobs ran concurrently. These are administrative job limits in seconds. They do not change the task horizon.

| Tasks | Workers | Start stagger (s) | Job limit (s) |
|---|---:|---:|---:|
| Blocks, bowls, T, dolls, numbers | 5 | 19 | 2,120 |
| Packing, sweeping, mugs | 3 | 25 | 2,450 |
| Folding, toast | 2 | 46 | 3,650 |
| Pouring | 1 | 22 | 2,270 |
| Laptop and headphones | 1 | 22 | 2,070 |

The two W03 checks reused the frozen bundle and layouts. Missing slots always score zero. We isolated laptop storage on its own GPU after intermittent failures. See the [incident index](incidents.json) and [practice scorecard](scorecard.md). We changed no simulation settings to work around these failures.

### Allocation accounting

The clean development record contains **10,036 scheduled slots** and 9,881 returned episodes. Of the returns, 9,876 matched scheduled layouts. We gave no credit to 5 extra returns and counted 160 missing scheduled slots as failures. The record includes diagnostics, replays in physics and unsuccessful pilots. Each full confirmation used the same 20 scheduled layouts per task. For each native result file we recomputed the reported `success_rate` from the binary `success` fields before matching scheduled layout indices. Partial credit in the separate `score` field never enters these counts.

| Allocation | GPU-hours |
|---|---:|
| Clean development, both rounds | 69.6993 |
| Previous independent evaluation, including failed and duplicate allocations | 6.7696 |
| Separate verification of repaired assets | 1.2519 |
| Earlier project on the same account budget | 67.0333 |
| **Total charged across these allocations** | **144.7542** |

The first row is the only one used for the clean scorecard. It includes all failed and interrupted development jobs. The earlier evaluation had 585 matching outcomes in 600 scored slots, plus a separate diagnostic with 300 returns. They use the [old program](heldout.md). We charge duplicate allocations without treating duplicate outcomes as new evidence. The total uses unrounded time charges.

Across 44 official storage task logs, 6 reported a GPU narrowphase error 700. Across all tasks, 6 of 6 such errors followed an invalid pose and 4 followed a collision stack warning. The largest request was 208,823,616 bytes. A 256 MiB stack would exceed every logged request. Testing it would require a separate infrastructure experiment, and we cannot tell from these logs whether it would prevent the invalid poses. The last two panels ran storage in a separate job and returned all scheduled results. No custom physics setting entered the scored runs.

## 4. Checks that require private evidence

The standalone edition omits raw traces, job identifiers, machine paths, cluster tooling and research history. The following commands require the original **clean** archive in `RUNS`. The wire check also needs the installed package from step 3. It runs twelve official dry runs and uses a local WebSocket connection. All images are from our own seed-0 clean practice.

```sh
uv run --frozen python -B tools/checkpoint.py "$RUNS"
uv run --frozen python -B tools/decisions.py --stage w03 --archive "$RUNS"
uv run --frozen python -B tools/choice_scope.py --archive "$RUNS"
uv run --frozen python -B tools/feedback.py --archive "$RUNS"
uv run --frozen python -B tools/wire.py --archive "$RUNS" --dojo "$DOJO"
```

We compared clean histories in three collections for each of the last two compression steps. Neither step changed a command on a compared input. The [command check](checkpoint.json) compares queue lengths, termination and exact float64 rows. Replay holds RGB fixed, so it tests only visited branches. Commands may end before the recording, or the recording may end first.

| Clean collection | Recordings or views | Calls compared | Command rows per program |
|---|---:|---:|---:|
| Core | 511 | 17,269 | 311,206 |
| Supplement | 138 | 5,958 | 116,367 |
| Arm-clear openings | 240 | 480 | 9,400 |

The two programs in each comparison both ended on 214 of 649 histories. In 90 histories both ended early, leaving 920 core and 15 supplement frames unused. They ended on the final frame of an incomplete recording in ten other cases and on the final frame of a complete recording in 114. For the remaining 435 histories the recording ran out while both programs still had actions to send. A separate adapter test interleaved the core histories across ten lanes, varying the order of active environments and resetting between 52 batches. It matched the isolated stream exactly. The [wire test](wire.json) covers reset, arm clearing and the first queue after clearing in 24 batches of ten. The same view fills the unused first RGB argument and supplies the actual second observation. Neither test can establish contact stability or zero-shot accuracy.

### Repeat both compression comparisons from RGB

The following command replays each recording from its first call. The private inventory identifies interrupted diagnostics and an empty startup failure. The public digests fix which recordings to include. The program compares action bytes, queue boundaries and termination. It then checks every private comparison entry and the corresponding public summary. Set `RUNS` to the absolute path of the clean archive.

```sh
uv run --frozen python -B - "$RUNS" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, 'tools')
import corpus, first_plan, report
root = Path(sys.argv[1])
more = root / 'continuation'
checks = json.loads(Path('docs/study.json').read_bytes())['checks']
a, b, c = map(Path, ('reference/next.py', 'reference/final.py', 'official/RGBCode/policy.py'))
for label, left, right in [('W02', a, b), ('W03', b, c)]:
    for name, base, suffix in [('core', root, ''), ('supplement', more, '-supplement')]:
        path = more / 'comparisons' / (label.lower() + suffix + '.json')
        saved = json.loads(path.read_bytes())
        inventory = saved['archive']
        partial = [k for k, v in inventory.items() if v['partial']]
        empty = [k for k, v in inventory.items() if v['episodes'] == 0]
        proof = checks[label][name]
        actual = corpus.compare(base, left, right, partial, empty=empty,
                                expected=proof['corpus_sha256'])
        assert actual == saved and report.comparison(actual) == proof
        print(label, name, actual['rows'], flush=True)
    views = checks[label]['opening']
    assert first_plan.compare(root, left, right, views['corpus_sha256']) == views
    print(label, 'openings', views['rows'], flush=True)
PY
```

### Regenerate the ledgers

To regenerate the portable records, use the private study checkout containing the full local Git history. The exporter recovers each original freeze from that history and checks the staged receipts. The commands write comparison files to a new directory.

```sh
out=$(mktemp -d)
uv run --frozen python -B tools/study.py --export "$RUNS/continuation" --output "$out/study.json"
cmp "$out/study.json" docs/study.json
uv run --frozen python -B tools/incidents.py --study "$out/study.json" \
    --export "$RUNS" --output "$out/incidents.json"
cmp "$out/incidents.json" docs/incidents.json
```

[Implementation choices](choices.md) · [Previous evaluation](heldout.md) · [Current program](../README.md)
