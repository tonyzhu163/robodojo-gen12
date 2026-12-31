"""Compare two trusted policies on the 240 clean Seed-0 survey frames.

python -B tools/first_plan.py runs A.py B.py [--expect-corpus HEX]

Each program sees the same cleared view at reset (inert input for the fixed
12-row park) and once more for its first plan. No third call, trajectory,
logged action comparison or success inference. Exit 0 means identical queues
and end flags, 1 a difference, 2 invalid evidence or a failed replay.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys

if __package__:
    from . import replay
else:
    import replay


# full05 REST -> CLEAR, ten smooth steps and two holds in little-endian float64.
PARK = '19c347725d4f73150b660c23ea76a020f6045c9ad5e8c2d5fdaa208e8231c454'


def inventory(root, expected=None):
    replay.require(not root.is_symlink(), root)
    runs = [root / ('g12c-survey-' + suffix) for suffix in 'abc']
    manifests = [replay.manifest(run) for run in runs]
    tasks = []
    for data, _ in manifests:
        replay.require(data['num_envs_mode'] == 'official' and data['num_envs'] == 10
                       and int(data['eval_num']) == 20, 'unexpected survey batch')
        tasks.extend(data['tasks'])
    replay.require(sorted(tasks) == sorted(replay.CLEAN), 'wrong task inventory')

    signature = sha256()
    entries = []
    for run, (data, raw) in zip(runs, manifests):
        signature.update(sha256(raw).digest())
        dirs = replay.directory(run / 'traces')
        replay.require([p.name for p in dirs] == sorted(data['tasks']), run)
        for task in dirs:
            lanes, images, texts = Counter(), set(), set()
            for folder in replay.directory(task):
                replay.require(re.fullmatch(r'[0-9]-[\w-]+', folder.name), folder)
                lanes[folder.name[0]] += 1
                files = replay.directory(folder)
                replay.require([p.name for p in files] == ['view.json', 'view.png']
                               and all(not p.is_symlink() and p.is_file() for p in files), folder)
                record = replay.regular(files[0])
                row = replay.parse(record)
                replay.require(set(row) == {'call', 'image', 'instruction', 'rgb'}
                               and type(row['call']) is int and row['call'] == 1
                               and row['rgb'] == 'view.png' and replay.digest(row['image'])
                               and isinstance(row['instruction'], str) and row['instruction'].strip(), folder)
                images.add(row['image'])
                texts.add(row['instruction'])
                signature.update(sha256(folder.relative_to(root).as_posix().encode()).digest())
                signature.update(sha256(record).digest())
                entries.append((folder, row))
            replay.require(lanes == Counter('0123456789'*2) and len(images) == 20
                           and len(texts) == 1, f'invalid sightings: {task}')
    value = signature.hexdigest()
    replay.require(expected is None or value == expected, 'survey digest mismatch')
    return entries, value


def run(code, rgb, instruction):
    ns = {'__name__': 'candidate'}
    exec(code, ns)
    memory = None
    result = []
    for i in range(2):
        frame = rgb.copy()
        frame.flags.writeable = False
        queue, memory = ns['policy'](frame, instruction, memory)
        block = replay.commands(queue, memory)
        if not i:
            replay.require(memory is not None and len(queue) == 12
                           and sha256(block).hexdigest() == PARK, 'invalid initial park')
        replay.require(block, 'missing first plan')
        result.append((len(queue), memory is None, block))
    return result


def compare(root, a, b, expected=None):
    entries, signature = inventory(root, expected)
    sources = [replay.regular(p) for p in (a, b)]
    codes = [compile(src, str(p), 'exec') for p, src in zip((a, b), sources)]
    streams = [sha256(), sha256()]
    rows, ended = [0, 0], [0, 0]
    different = 0
    for folder, record in entries:
        rgb = replay.frame(folder, record)
        plans = [run(code, rgb, record['instruction']) for code in codes]
        different += plans[0] != plans[1]
        for side, plan in enumerate(plans):
            for count, end, block in plan:
                rows[side] += count
                ended[side] += end
                streams[side].update(struct.pack('<Q?', count, end))
                streams[side].update(block)
    outputs = [stream.hexdigest() for stream in streams]
    return dict(corpus_sha256=signature, policy_sha256=[sha256(src).hexdigest() for src in sources],
                frames=len(entries), decisions=len(entries), compared_calls=2*len(entries),
                rows=rows, ended=ended, different=different, output_sha256=outputs,
                common_output_sha256=None if different else outputs[0])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('runs', 'a', 'b'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--expect-corpus')
    args = parser.parse_args(argv)
    try:
        report = compare(args.runs, args.a, args.b, args.expect_corpus)
    except Exception as exc:
        print(f'first plan failed: {exc}', file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(bool(report['different']))


if __name__ == '__main__':
    sys.exit(main())
