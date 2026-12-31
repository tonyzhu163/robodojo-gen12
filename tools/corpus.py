"""Exact local A/B over archived development RGB, including failed prefixes.

Use --partial JOB_NAME to explicitly include a failed or retried run whose
directories differ from the scheduled manifest. Such runs must have used a
full recorder. Include every surviving recording and count it separately.
Use --empty JOB_NAME for a documented startup failure with no calls or results.
The certification concerns fixed inputs only, never counterfactual physics.
"""
import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import cv2
import replay


def startup_failure(folder, tasks, status):
    """A zero-frame exception may never hide a surviving recording or score."""
    replay.require(status == 'failed' and replay.regular(folder/'status').strip() == b'1', folder)
    replay.require(not replay.directory(folder/'eval_result'), 'unexpected evaluation output')
    trace = replay.directory(folder/'traces')
    replay.require({p.name for p in trace} == set(tasks)
                   and not any(replay.directory(p) for p in trace), 'unexpected trace content')


def inputs(root, partial, empty=()):
    jobs = replay.parse(replay.regular(root / 'jobs.json'))
    all_runs = {}
    for j in jobs.values():
        if not j.get('trace') or j.get('survey') or j['status'] not in ('completed', 'stopped', 'failed'):
            continue
        name = j['name']
        replay.require(re.fullmatch('[a-z0-9-]+', name) and name not in all_runs, name)
        all_runs[name] = j
    replay.require(set(empty) < set(all_runs) and set(partial) <= set(all_runs)
                   and set(partial).isdisjoint(empty) and len(empty) == len(set(empty)),
                   'empty or unknown archive')
    for name, job in sorted(all_runs.items()):
        folder = root / name
        data, raw = replay.manifest(folder)
        replay.require(int(data['eval_num']) == job['n'] and ','.join(data['keys']) == job['tasks'], name)
        if name in empty:
            startup_failure(folder, data['tasks'], job['status'])
            entries, digest = [], sha256(b'empty\0' + raw).hexdigest()
        elif name not in partial:
            lanes = job.get('lanes')
            samples = [name + '=' + ','.join(map(str, lanes))] if lanes else []
            entries, digest = replay.inventory([folder], None, samples)
        else:
            replay.require(not job.get('lanes') and job['n'] <= 3, name)
            h = sha256(b'partial\0' + raw)
            entries = []
            for task in replay.directory(folder / 'traces'):
                replay.require(task.name in data['tasks'], name)
                for episode in replay.directory(task):
                    replay.require(re.fullmatch(r'[0-9]+-[\w-]+', episode.name), episode)
                    calls, record = replay.records(episode)
                    key = f'0/{task.name}/{episode.name}'
                    h.update(sha256(key.encode()).digest() + sha256(record).digest())
                    entries.append((key, episode, calls, data['policy_sha256']))
            replay.require(entries, 'no surviving calls for ' + name)
            digest = h.hexdigest()
        yield name, digest, entries


def initialize(sources):
    global PROGRAMS
    cv2.setNumThreads(1)
    PROGRAMS = [compile(source, '<policy>', 'exec') for source in sources]


def check(entry):
    name, folder, calls, logged = entry
    frames = [replay.frame(folder, row) for row in calls]
    (left, a), (right, b) = [replay.run(code, frames, calls) for code in PROGRAMS]
    complete = calls[-1]['end'] and a['ended'] and b['ended'] and len(left) == len(right) == len(calls)
    return dict(episode=name, captured=len(calls), recorded_policy=logged, a=a, b=b,
                complete=complete, first_diff=replay.first_difference(left, right))


def compare(root, a, b, partial, workers=1, expected=None, empty=()):
    sources = [replay.regular(p) for p in (a, b)]
    tasks = []
    archive = {}
    for name, digest, entries in inputs(root, partial, empty):
        archive[name] = dict(trace_sha256=digest, partial=name in partial, episodes=len(entries))
        for key, path, calls, logged in entries:
            tasks.append((name + key[1:], path, calls, logged))
    replay.require(tasks, 'no comparisons')
    signature = sha256(json.dumps(archive, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    replay.require(expected is None or expected == signature, 'archive digest changed')
    if workers == 1:
        initialize(sources)
        records = list(map(check, tasks))
    else:
        with ProcessPoolExecutor(max_workers=workers, initializer=initialize, initargs=(sources,)) as pool:
            records = list(pool.map(check, tasks))
    return dict(corpus_sha256=signature, policy_sha256=[sha256(p).hexdigest() for p in sources],
                archive=archive, episodes=records, total=len(records),
                complete=sum(r['complete'] for r in records),
                frames=sum(r['captured'] for r in records),
                compared_calls=sum(min(r['a']['calls'], r['b']['calls']) for r in records),
                rows=[sum(r[side]['rows'] for r in records) for side in ('a', 'b')],
                different=sum(r['first_diff'] is not None for r in records))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='private runs directory containing jobs.json')
    parser.add_argument('a', type=Path)
    parser.add_argument('b', type=Path)
    parser.add_argument('--partial', action='append', default=[])
    parser.add_argument('--empty', action='append', default=[])
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=1)
    parser.add_argument('--expect-corpus')
    args = parser.parse_args()
    result = compare(args.root, args.a, args.b, args.partial, args.workers, args.expect_corpus, args.empty)
    print(json.dumps(result, sort_keys=True, indent=2))
    raise SystemExit(int(result['different'] > 0))
