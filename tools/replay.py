"""Compare trusted policy sources on clean Seed-0 captures, without simulation.

python -B tools/replay.py A.py B.py RUNFOLDER... [--expect-trace SHA256]

Exit 0 means exact equality on available calls, 1 means a policy difference
and 2 means invalid evidence or a failed replay. Logged commands are a separate
diagnostic. A different build or platform may give a different logged digest.
Complete means both candidates and the recording ended on the same call.
Subsequent frames after any divergence are fixed inputs, not live outcomes.
Use --expect-trace on later comparisons to pin the ordered runs, raw manifests
and records. The recorder stores instruction text and separate RGB hashes.
"""
import argparse
from hashlib import sha256
from itertools import zip_longest
import json
from pathlib import Path
import re
import struct
import sys

import cv2
import numpy as np


CLEAN = set("""stack_bowls push_T pack_objects_into_box fold_clothes hang_mugs
sweep_blocks pour_liquid_into_cup make_toast arrange_largest_number
sort_nesting_dolls_by_size store_laptop_and_headphones stack_blocks""".split())


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def parse(raw):
    def unique(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), 'ambiguous JSON keys')
        return data
    return json.loads(raw, object_pairs_hook=unique)


def regular(path):
    require(not path.is_symlink() and path.is_file(), path)
    return path.read_bytes()


def directory(path):
    require(not path.is_symlink() and path.is_dir(), path)
    return sorted(path.iterdir())


def manifest(root):
    require(not root.is_symlink(), root)
    raw = regular(root/'perf_manifest.json')
    data = parse(raw)
    tasks = data['tasks']
    require(type(data['seed']) is int and data['seed'] == 0
            and data['has_random_tasks'] is False and isinstance(tasks, list)
            and tasks and len(tasks) == len(set(tasks)) and set(tasks) <= CLEAN
            and isinstance(data['layouts'], dict) and set(data['layouts']) == set(tasks), f'unsafe split: {root}')
    keys = data['keys']
    require(isinstance(keys, list) and len(keys) == len(tasks)
            and all(isinstance(k, str) and '_random' not in k for k in keys), root)
    count = int(data['eval_num'])
    require(str(count) == str(data['eval_num']) and count > 0
            and digest(data['policy_sha256'])
            and data['checkpoint'] == 'rgb-' + data['policy_sha256'][:16]
            and type(data['policy_bytes']) is int and data['policy_bytes'] > 0, root)
    for layout in data['layouts'].values():
        require(type(layout['count']) is int and layout['count'] == count
                and digest(layout['prefix_sha256']), root)
    return data, raw


def records(folder):
    files = directory(folder)
    raw = regular(folder/'records.jsonl')
    calls = [parse(line) for line in raw.splitlines()]
    require(calls and len(files) == len(calls)+1, f'missing or extra files: {folder}')
    for i, row in enumerate(calls):
        require(row['rgb'] == f'{i:04d}.png' and digest(row['image'])
                and digest(row['commands']) and type(row['length']) is int
                and row['length'] >= 0 and row['end'] is (row['length'] == 0)
                and (not row['end'] or (i == len(calls)-1 and row['commands'] == sha256().hexdigest()))
                and isinstance(row['instruction'], str) and row['instruction'].strip()
                and row['instruction'] == calls[0]['instruction'], f'bad call {folder} #{i}')
    return calls, raw


def selection(roots, requests):
    samples = {}
    for request in requests:
        name, _, lanes = request.partition('=')
        ids = lanes.split(',')
        require(1 <= len(ids) <= 3 and len(set(ids)) == len(ids)
                and all(re.fullmatch('1?[0-9]', i) for i in ids)
                and len(set(map(len, ids))) == 1, request)
        require(name not in samples and sum(root.name == name for root in roots) == 1,
                f'unknown or ambiguous sample: {name}')
        samples[name] = sorted(ids)
    return samples


def inventory(roots, expected, samples=()):
    # Check every split before exploring any trace tree. Pin the exact records,
    # including the instruction strings and the per-call raw RGB digests.
    selected = selection(roots, samples)
    manifests = [manifest(root) for root in roots]
    trace = sha256()
    episodes = []
    for index, (root, (data, raw)) in enumerate(zip(roots, manifests)):
        lanes = selected.get(root.name)
        if lanes:
            require(data['num_envs'] == 10 and data['num_envs_mode'] == 'official'
                    and int(data['eval_num']) == 10*len(lanes[0]),
                    f'wrong number of practice batches for selection: {root}')
            trace.update(('lanes=' + ','.join(lanes)).encode())
        trace.update(sha256(raw).digest())
        tasks = directory(root/'traces')
        require([p.name for p in tasks] == sorted(data['tasks']), root)
        for task in tasks:
            folders = directory(task)
            if lanes:
                require(sorted(p.name.partition('-')[0] for p in folders) == lanes,
                        f'unexpected recording lanes: {task}')
            else:
                require(len(folders) == int(data['eval_num']), task)
            for folder in folders:
                require(re.fullmatch(r'[0-9]+-[\w-]+', folder.name), folder)
                calls, raw = records(folder)
                name = f'{index}/{task.name}/{folder.name}'
                trace.update(sha256(name.encode()).digest())
                trace.update(sha256(raw).digest())
                episodes.append((name, folder, calls, data['policy_sha256']))
    value = trace.hexdigest()
    require(expected is None or expected == value, 'trace digest mismatch')
    return episodes, value


def frame(folder, row):
    path = folder/row['rgb']
    bgr = cv2.imdecode(np.frombuffer(regular(path), np.uint8), cv2.IMREAD_UNCHANGED)
    require(bgr is not None and bgr.dtype == np.uint8 and bgr.shape == (480, 640, 3), path)
    rgb = bgr[:, :, ::-1].copy()
    require(sha256(rgb).hexdigest() == row['image'], f'RGB digest mismatch: {path}')
    return rgb


def commands(rows, memory):
    require(isinstance(rows, list), 'policy must return a list of rows')
    if not rows:
        require(memory is None, 'empty queue with live memory')
        return b''
    a = np.asarray(rows, dtype='<f8')
    require(a.shape == (len(rows), 14) and np.isfinite(a).all(), 'invalid commands')
    return a.tobytes()


def run(code, frames, calls):
    # Fresh globals and memory per episode, independent even for A == B.
    ns = {'__name__': 'candidate'}
    exec(code, ns)
    memory = None
    output = []
    stream = sha256()
    mismatch = boundaries = rows = 0
    for rgb, record in zip(frames, calls):
        image = rgb.copy()
        image.flags.writeable = False
        queue, memory = ns['policy'](image, record['instruction'], memory)
        block = commands(queue, memory)
        output.append(block)
        stream.update(struct.pack('<Q?', len(queue), not block))
        stream.update(block)
        rows += len(queue)
        boundaries += (len(queue), not block) != (record['length'], record['end'])
        mismatch += sha256(block).hexdigest() != record['commands']
        if not block:
            break
    return output, dict(rows=rows, calls=len(output), ended=not output[-1],
                        sha256=stream.hexdigest(), log_queue_diffs=boundaries,
                        log_command_diffs=mismatch)


def first_difference(left, right):
    # Each block represents exactly one queue. An empty block marks the end.
    return next((i for i, (u, v) in enumerate(zip_longest(left, right)) if u != v), None)


def compare(a, b, roots, expected=None, samples=()):
    require(roots and len({p.resolve() for p in roots}) == len(roots), 'duplicate run')
    episodes, trace = inventory(roots, expected, samples)
    sources = [regular(p) for p in (a, b)]
    codes = [compile(src, str(p), 'exec') for p, src in zip((a, b), sources)]
    reports = []
    for name, folder, calls, logged in episodes:
        # Also verify the tail if either program terminates before the capture.
        frames = [frame(folder, row) for row in calls]
        (left, x), (right, y) = [run(code, frames, calls) for code in codes]
        diff = first_difference(left, right)
        compared = min(len(left), len(right))
        complete = calls[-1]['end'] and compared == len(calls) and x['ended'] and y['ended']
        reports.append(dict(episode=name, recorded_policy=logged, captured=len(calls),
                            instruction_sha256=sha256(calls[0]['instruction'].encode()).hexdigest(),
                            capture_end=calls[-1]['end'], compared=compared,
                            complete=complete, first_diff=diff, a=x, b=y))
    return dict(trace_sha256=trace, policy_sha256=[sha256(s).hexdigest() for s in sources],
                episodes=reports, total=len(reports), frames=sum(r['captured'] for r in reports),
                compared=sum(r['compared'] for r in reports),
                complete=sum(r['complete'] for r in reports),
                prefix=sum(not r['complete'] for r in reports),
                different=sum(r['first_diff'] is not None for r in reports))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('a', type=Path)
    parser.add_argument('b', type=Path)
    parser.add_argument('runs', type=Path, nargs='+')
    parser.add_argument('--expect-trace')
    parser.add_argument('--sample', action='append', default=[], metavar='RUN=I,J,K',
                        help='Require exactly these recording positions in practice (0..9 or 10..19)')
    args = parser.parse_args(argv)
    try:
        report = compare(args.a, args.b, args.runs, args.expect_trace, args.sample)
    except Exception as exc:
        print(f'replay failed: {exc}', file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(bool(report['different']))


if __name__ == '__main__':
    sys.exit(main())
