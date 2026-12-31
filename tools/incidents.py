"""Audit physics diagnostics separately from scoring the clean practice runs.

Only --export reads private logs. The portable receipts keep the log digest,
ordered diagnostic labels and requested stack capacities. They contain no
scene identifiers, instructions or raw log text. The portable check can verify
coverage and accounting, but can't attest the private log contents on its own.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import study
from trials import ROOT, TASKS, require, read


STORAGE = TASKS['laptop']
PATTERNS = {
    'collision_stack': rb'PxGpuDynamicsMemoryConfig::collisionStackSize buffer overflow',
    'invalid_pose': rb'Invalid PhysX transform detected',
    'abandoned': rb'broken envs=',
    'narrowphase_700': rb'Synchronizing GPU Narrowphase failed! 700\b',
    'illegal_address': rb'cudaErrorIllegalAddress',
}
CAPACITY = rb'collisionStackSize buffer overflow[^\r\n]*?at least (\d+) in the scene desc'
DROPPED = rb'collisionStackSize buffer overflow[^\r\n]*?Contacts have been dropped'


def parse(raw):
    """Keep first-occurrence order. Error messages can repeat after a fault."""
    positions = [(match.start(), label) for label, pattern in PATTERNS.items()
                 if (match := re.search(pattern, raw))]
    return dict(log_sha256=sha256(raw).hexdigest(),
                events=[name for _, name in sorted(positions)],
                bytes_requested=[int(n) for n in re.findall(CAPACITY, raw)],
                dropped_contacts=bool(re.search(DROPPED, raw)))


def eligible(r):
    return (r['mode'], r['seed'], r['trace'], r['num_envs'], r['eval_num']) == (
        'official-fast', 0, False, 10, 20)


def inventory(rows):
    seen = set()
    for r in rows:
        if not eligible(r):
            continue
        for task, bits in sorted(r['bits'].items()):
            key = (r['trial'], task)
            require(task in TASKS.values() and key not in seen and
                    re.fullmatch('[01-]{20}', bits), 'unexpected task, duplicate or bad slots')
            seen.add(key)
            yield dict(trial=key[0], task=task, missing=bits.count('-'),
                       policy_sha256=r['policy_sha256'], outcomes=bits)


def matching(job, r, public, path):
    """Check private-to-public provenance before opening the corresponding log."""
    fields = ('trial', 'commit_sha', 'policy_sha256', 'bits', 'shared_runtime', 'layout_sha256')
    require(eligible(public) and all(public[k] == r[k] for k in fields), 'not the study run')
    matched = [j for j in public['jobs'].values() if j['tasks'] == job['tasks']]
    require(len(matched) == 1 and all(matched[0][k] == job[k] for k in ('status','charge_seconds')),
            'not the study job')
    pin = matched[0].get('manifest_sha256')
    if pin is not None:
        require(sha256(path.read_bytes()).hexdigest() == pin, 'manifest checksum')
    m = read(path)
    require(m['seed'] == 0 and m['has_random_tasks'] is False and m['num_envs_mode'] == 'official'
            and m['num_envs'] == 10 and str(m['eval_num']) == '20' and m['tasks'] == job['tasks']
            and set(job['tasks']) <= set(TASKS.values()) and m['shared_runtime'] == r['shared_runtime']
            and set(m['layouts']) == set(job['tasks']) and m['policy_sha256'] == r['policy_sha256']
            and all(m['layouts'][t]['prefix_sha256'] == r['layout_sha256'][t]
                    and m['layouts'][t]['count'] == 20 for t in job['tasks']), 'wrong manifest')


def export(folder, rows):
    expected = list(inventory(rows))
    logs = {}
    wanted = {(r['session'],r['trial']):r for r in rows if eligible(r)}
    for session,d in zip(study.SESSIONS, [folder, folder/'continuation'], strict=True):
        for line in (d/'trials.jsonl').read_text().splitlines():
            r = json.loads(line)
            if not eligible(r):
                continue
            for job in r['jobs'].values():
                name = job['name']
                require(re.fullmatch(r'g12[cu]-[a-zA-Z0-9_-]+', name), 'bad job name')
                p = d/name
                identity = session, r['trial']
                require(identity in wanted, 'unexpected trial')
                matching(job, r, wanted[identity], p/'perf_manifest.json')
                for task in job['tasks']:
                    key = (r['trial'], task)
                    require(key not in logs, 'multiple task logs')
                    logs[key] = p/'smoke_results'/name/'logs'/(task+'.log')
    require(set(logs) == {(x['trial'], x['task']) for x in expected}, 'log inventory mismatch')
    return [x | parse(logs[x['trial'], x['task']].read_bytes()) for x in expected]


def verify(receipts, rows):
    totals = Counter()
    require(receipts and len(receipts) == len(list(inventory(rows))), 'receipt count')
    for obs, expected in zip(receipts, inventory(rows), strict=True):
        require(obs.keys() == expected.keys() | {'log_sha256','events','bytes_requested','dropped_contacts'}
                and all(obs[k] == v for k,v in expected.items()), 'receipt mismatch')
        require(re.fullmatch('[a-f0-9]{64}', obs['log_sha256']), 'log hash')
        events, sizes = obs['events'], obs['bytes_requested']
        require(isinstance(events, list) and set(events) <= PATTERNS.keys()
                and len(events) == len(set(events)), 'unknown or duplicate event')
        require(isinstance(sizes, list) and all(type(n) is int and n > 0 for n in sizes)
                and type(obs['dropped_contacts']) is bool
                and (not sizes and not obs['dropped_contacts'] or 'collision_stack' in events),
                'collision stack evidence')
        totals['logs'] += 1
        totals['missing'] += obs['missing']
        totals['storage_logs'] += int(obs['task'] == STORAGE)
        totals['largest_request'] = max(totals['largest_request'], *sizes, 0)
        totals['dropped_contacts'] += obs['dropped_contacts']
        totals.update(events)
        if 'narrowphase_700' in events:
            n = events.index('narrowphase_700')
            totals['storage_700'] += int(obs['task'] == STORAGE)
            totals['stack_before_700'] += int('collision_stack' in events[:n])
            totals['invalid_before_700'] += int('invalid_pose' in events[:n])
            totals['missing_in_700'] += obs['missing']
    return dict(totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', default=ROOT/'docs/study.json', type=Path)
    parser.add_argument('--output', default=ROOT/'docs/incidents.json', type=Path)
    parser.add_argument('--export', type=Path, help='private clean runs directory')
    args = parser.parse_args()
    proof = read(args.study)
    study.verify(proof)
    rows = study.combined(study.histories(), proof['continuation'])
    if args.export:
        events = export(args.export, rows)
        verify(events, rows)
        args.output.write_text(json.dumps(events, separators=(',',':'))+'\n')
    print(json.dumps(verify(read(args.output), rows), sort_keys=True))
