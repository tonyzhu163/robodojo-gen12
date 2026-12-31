"""Export verifiable development evidence without host, path or job identifiers.

Render the checked aggregate with tools/progress.py or tools/frontier.py.
The input comes from tools/trials.py and optionally tools/corpus.py.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import progress
from trials import DOJO, TASKS, require, read


def digest(s, size=64):
    require(isinstance(s, str) and re.fullmatch(f'[0-9a-f]{{{size}}}', s), 'invalid digest')
    return s


def count(n):
    require(type(n) == int and n >= 0, 'invalid count')
    return n


def environment(source):
    require(source['dojo_commit'] == DOJO and re.fullmatch(r'Python 3\.12\.\d+', source['python']),
            'unexpected runtime')
    return dict(dojo_commit=DOJO, python=source['python'],
                native_tgz_sha256=digest(source['native_tgz_sha256']),
                uv_linux_tgz_sha256=digest(source['uv_linux_tgz_sha256']))


def sealed_job(m, r, j, pin, freeze_hash):
    """Check job-local runtime fingerprints before dropping private paths."""
    require((m['freeze_sha256'], m['frozen_files']) == (freeze_hash, pin['files'])
            and len(pin['files']) == 13 and pin['files']['policy.py'] == r['policy_sha256']
            and m['policy_bytes'] == pin['policy_bytes'] == r['policy_bytes']
            and m['policy_sha256'] == r['policy_sha256']
            and m['checkpoint'] == pin['checkpoint'] == 'rgb-' + r['policy_sha256'][:16],
            'frozen package mismatch')
    require(m['seed'] == r['seed'] == 0 and m['has_random_tasks'] is False
            and m['num_envs_mode'] == r['num_envs_mode'] == 'official'
            and m['num_envs'] == r['num_envs'] == 10 and str(m['eval_num']) == str(r['eval_num']) == '20'
            and r['mode'] == 'official-fast' and r['trace'] is False
            and m['tasks'] == j['tasks'] and set(m['layouts']) == set(j['tasks'])
            and all(m['layouts'][t]['prefix_sha256'] == r['layout_sha256'][t]
                    and m['layouts'][t]['count'] == 20 for t in j['tasks'])
            and m['shared_runtime'] == r['shared_runtime'], 'frozen run mismatch')


def attest(rows, archive, freeze):
    """Join the evaluated transport to the policy for all final-source runs."""
    pin, checksum = read(freeze), sha256(freeze.read_bytes()).hexdigest()
    found = 0
    for r in rows:
        if r['policy_sha256'] != pin['files']['policy.py']:
            continue
        require(r['commit_sha'] == r['launcher_sha'], 'unmatched launcher')
        for j in r['jobs'].values():
            name = j['name']
            require(re.fullmatch(r'[A-Za-z0-9_-]+', name), 'bad job name')
            manifest = archive/name/'perf_manifest.json'
            sealed_job(read(manifest), r, j, pin, checksum)
            j['freeze_sha256'] = checksum
            j['manifest_sha256'] = sha256(manifest.read_bytes()).hexdigest()
            found += 1
    require(found, 'no runs for the frozen program')


def records(rows, *, all_official=False):
    """Rebuild counts from the per-slot observations and charge receipts."""
    trials, layouts = set(), {}
    total = Counter()
    pins = {}
    compact = set()
    for r in rows:
        title, phase, mode, n = r['trial'], r['phase'], r['mode'], count(r['eval_num'])
        require(re.fullmatch('[a-zA-Z0-9 ]{1,32}', title) and title not in trials, 'bad trial')
        trials.add(title)
        require(phase in ('observe', 'instrument', 'expand', 'repair', 'confirm',
                          'algorithmic', 'formatting', 'repeat'), 'bad phase')
        envs, trace = count(r['num_envs']), r['trace']
        require(count(r['seed']) == 0 and type(trace) == bool and 1 <= n <= 20
                and envs == min(10, n), 'bad seed, count or capture mode')
        env_mode = 'official' if envs == 10 else f'dev-clamped:{envs}'
        require(r['num_envs_mode'] == env_mode and (mode == 'dev-fast' or
                mode == 'official-fast' and n == 20 and not trace), 'bad protocol')
        bits = r['bits']
        require(bits and bits.keys() <= set(TASKS.values())
                and bits.keys() == r['layout_sha256'].keys(), 'task scope')
        for task, seq in bits.items():
            require(len(seq) == n and re.fullmatch('[01-]+', seq), 'bad slot values')
            h = digest(r['layout_sha256'][task])
            require(layouts.setdefault((task, n), h) == h, 'changed layout set')
        subs = r['substitutions']
        require(subs.keys() <= bits.keys(), 'unknown substitution')
        for task, extras in subs.items():
            require(len(extras) <= bits[task].count('-') and all(
                re.fullmatch('[0-9]+', slot) and int(slot) >= n and type(win) == bool
                for slot, win in extras.items()), 'bad substitution')

        # A traced observation can use the same policy text with a recording
        # adapter. It is never an attestation of the complete frozen bundle.
        observation = phase == 'observe' and mode == 'dev-fast' and trace
        if phase == 'formatting':
            require(mode == 'official-fast', 'unconfirmed formatting')
            compact.add(r['policy_sha256'])
        # The initial release pinned compact confirmations. The continuation
        # also verifies and publishes hashes for every readable confirmation.
        # A later dev-fast experiment can reuse a readable controller with
        # a trace adapter. Do not label that experiment a sealed run.
        prove = (r['policy_sha256'] in compact and not observation) or (
            all_official and mode == 'official-fast')
        if prove:
            pins.setdefault(r['policy_sha256'], None)
        jobs, assigned = {}, []
        for i, j in enumerate(r['jobs'].values(), 1):
            status = j['status']
            charge = j['charge_seconds']
            require(status in ('completed', 'failed', 'stopped') and type(charge) in (int, float)
                    and math.isfinite(charge) and charge >= 0, 'unsettled job')
            assigned.extend(j['tasks'])
            jobs[str(i)] = dict(status=status, tasks=j['tasks'], charge_seconds=charge)
            if prove:
                require('freeze_sha256' in j and 'manifest_sha256' in j, 'missing runtime proof')
                checksum = digest(j['freeze_sha256'])
                require(pins[r['policy_sha256']] in (None, checksum), 'different frozen runtime')
                pins[r['policy_sha256']] = checksum
                jobs[str(i)].update(freeze_sha256=checksum, manifest_sha256=digest(j['manifest_sha256']))
        require(sorted(assigned) == sorted(bits), 'task allocation')
        seconds = math.fsum(j['charge_seconds'] for j in jobs.values())
        wins = {task: seq.count('1') for task, seq in bits.items()}
        missing = sum(s.count('-') for s in bits.values())
        scheduled = len(bits)*n
        reported = scheduled - missing
        returned = reported + sum(map(len, subs.values()))
        total.update(scheduled=scheduled, reported=reported, returned=returned, seconds=seconds)
        score = sum(wins.values())/scheduled
        measures = dict(scheduled=scheduled, reported=reported, returned=returned, missing=missing,
                        successes=sum(wins.values()), per_task=wins, subset_mean=score,
                        macro=score if len(bits) == len(TASKS) else None, gpu_hours=seconds/3600,
                        cumulative_gpu_hours=total['seconds']/3600, cumulative_reported=total['reported'],
                        cumulative_returned=total['returned'], cumulative_scheduled=total['scheduled'])
        require(all(r[k] == v for k, v in measures.items()), 'ledger totals disagree')
        launcher = r['launcher_sha']
        yield dict(trial=title, phase=phase, commit_sha=digest(r['commit_sha'], 40),
                   policy_bytes=count(r['policy_bytes']), policy_sha256=digest(r['policy_sha256']),
                   launcher_sha=None if launcher is None else digest(launcher, 40),
                   mode=mode, seed=0, eval_num=n, num_envs=envs, num_envs_mode=env_mode,
                   trace=trace, jobs=jobs, shared_runtime=environment(r['shared_runtime']),
                   layout_sha256=r['layout_sha256'], bits=bits, substitutions=subs, **measures)


def comparison(r):
    """Keep aggregate A/B results and a commitment to each ordered command stream."""
    policies = [digest(s) for s in r['policy_sha256']]
    require(len(policies) == 2, 'expected two programs')
    records = r['episodes']
    tasks = {}
    streams = [sha256(), sha256()]
    rows = [0, 0]
    frames = compared = complete = different = 0
    for e in records:
        _, task, _ = e['episode'].split('/')
        require(task in TASKS.values() and type(e['complete']) is bool, 'bad recording')
        changed = e['first_diff'] is not None
        pair = e['a'], e['b']
        fields = ('sha256', 'rows', 'calls', 'ended')
        require(changed == any(pair[0][k] != pair[1][k] for k in fields), 'inconsistent command evidence')
        frames += count(e['captured'])
        complete += int(e['complete'])
        different += int(changed)
        compared += min(count(side['calls']) for side in pair)
        for i, side in enumerate(pair):
            rows[i] += count(side['rows'])
            streams[i].update(bytes.fromhex(digest(side['sha256'])))
        tasks.setdefault(task, Counter()).update(total=1, different=int(changed),
                                                 complete=int(e['complete']))
    summary = dict(total=len(records), complete=complete, frames=frames, compared_calls=compared,
                   different=different, rows=rows)
    require(records and all(r[k] == v for k, v in summary.items()), 'replay totals disagree')
    return dict(policy_sha256=policies, corpus_sha256=digest(r['corpus_sha256']),
                per_task=tasks, command_sha256=[h.hexdigest() for h in streams], **summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ledger', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('comparisons', type=Path, nargs='*')
    parser.add_argument('--freeze', type=Path, help='check runtime pins in the private job archive')
    args = parser.parse_args()
    with args.ledger.open(encoding='utf-8') as f:
        rows = list(map(json.loads, f))
    if args.freeze:
        attest(rows, args.ledger.parent, args.freeze)
    public = list(records(rows))
    summary = [comparison(read(p)) for p in args.comparisons]
    page = progress.render(public)
    export = {'progress.html': page + '\n',
              'parity.json': json.dumps(summary, sort_keys=True, indent=2) + '\n',
              'evidence.jsonl': ''.join(json.dumps(r, sort_keys=True) + '\n' for r in public)}
    inputs = {p.resolve() for p in [args.ledger, *args.comparisons]}
    args.out.mkdir(exist_ok=True, parents=True)
    for name in export:
        dest = args.out / name
        require(not dest.is_symlink() and dest.resolve() not in inputs
                and (not dest.exists() or dest.stat().st_nlink == 1), 'unsafe destination')
    for name, body in export.items():
        (args.out / name).write_text(body, encoding='utf-8')


if __name__ == '__main__':
    main()
