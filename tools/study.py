"""Regenerate the public, clean-only evidence from two private development ledgers.

This module never reads independent evaluation inputs. The portable report
contains per-layout outcomes for practice, file digests and costs. It excludes
logs, instructions, names of allocations and notes. Running without --export
only reads the two portable files and verifies their consistency.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess

import report
from trials import ROOT, TASKS, read, ledger, require

TASK_NAMES = sorted(TASKS.values())
SESSIONS = ('initial', 'continuation')
HISTORY = ROOT / 'docs/evidence.jsonl'


def digest(raw):
    return sha256(raw).hexdigest()


def attest(folder):
    """Rebuild allocations, check the frozen files and export safe fields."""
    raw = list(ledger(folder))
    require(raw == [json.loads(s) for s in (folder/'trials.jsonl').read_text().splitlines()],
            'stale private ledger')
    for row in raw:
        if row['mode'] != 'official-fast':
            continue
        commit = report.digest(row['commit_sha'], 40)
        binary = subprocess.check_output(['git', 'show', commit + ':official/freeze.json'], cwd=ROOT)
        for j in row['jobs'].values():
            manifest = folder/j['name']/'perf_manifest.json'
            report.sealed_job(read(manifest), row, j, json.loads(binary), digest(binary))
            j['manifest_sha256'] = digest(manifest.read_bytes())
            j['freeze_sha256'] = digest(binary)
    return list(report.records(raw, all_official=True))


def combined(old, new):
    """The two ledgers each start at zero. Never double-count a trial."""
    require(old and new, 'both rounds required')
    names, layouts = set(), {}
    result = []
    for rows, session in zip([old, new], SESSIONS, strict=True):
        safe = list(report.records(rows, all_official=(session=='continuation')))
        require(safe == rows, 'unexpected evidence fields')
        for row in safe:
            name = row['trial']
            require(name not in names, 'duplicate trial')
            names.add(name)
            for task, signature in row['layout_sha256'].items():
                require(layouts.setdefault((task, row['eval_num']), signature) == signature,
                        'layout mismatch between rounds')
            result.append(dict(row, session=session))
    return result


def chain(rows, overrides):
    """Keep all full checks, including failures, with explicit branch parents."""
    seen, panels = {}, []
    for r in rows:
        if (r['mode'], r['eval_num'], r['num_envs'], r['trace']) != ('official-fast', 20, 10, False):
            continue
        if sorted(r['bits']) != TASK_NAMES:
            continue
        key = r['trial']
        parent = overrides.get(key, panels[-1]['trial'] if panels else None)
        require(parent in seen or (not panels and parent is None), 'missing or forward parent')
        if panels:
            require(r['shared_runtime'] == panels[0]['shared_runtime'], 'changed simulation runtime')
        phase = r['phase']
        if phase == 'repeat':
            require(parent and r['policy_sha256'] == seen[parent]['policy_sha256']
                    and r['policy_bytes'] == seen[parent]['policy_bytes'], 'different repeat')
        change = r['policy_bytes'] - seen[parent]['policy_bytes'] if parent else None
        if phase in ('formatting', 'algorithmic'):
            require(parent and change < 0, 'compression must shrink')
        item = dict(r, parent=parent, change=change, complete=not r['missing'] and all(
            j['status'] == 'completed' for j in r['jobs'].values()))
        seen[key] = item
        panels.append(item)
    require(set(overrides) <= seen.keys(), 'unknown trial in branch map')
    return panels


def frontier(panels, *, complete_only=False):
    """Pool identical sources. Missing slots score zero in the primary view."""
    by_source = defaultdict(list)
    for r in panels:
        if not complete_only or r['complete']:
            by_source[r['policy_sha256']].append(r)
    points = []
    for fingerprint, rows in by_source.items():
        sizes = {r['policy_bytes'] for r in rows}
        require(len(sizes) == 1, 'conflicting byte counts')
        points.append(dict(policy_sha256=fingerprint, size=sizes.pop(),
                           names=[r['trial'] for r in rows],
                           wins=sum(r['successes'] for r in rows), n=len(rows),
                           missing=sum(r['missing'] for r in rows)))
    best = None
    for p in sorted(points, key=lambda x: (x['size'], -x['wins']/x['n'])):
        # Keep identical rates at the same byte count on the frontier together.
        if best is not None:
            delta = p['wins']*best['n'] - best['wins']*p['n']
            if delta < 0 or delta == 0 and p['size'] > best['size']:
                continue
        yield p
        best = p


def totals(rows):
    seconds = math.fsum(j['charge_seconds'] for r in rows for j in r['jobs'].values())
    return dict(seconds=seconds, trials=len(rows),
                **{k: sum(r[k] for r in rows) for k in ('scheduled','missing','reported','returned')})

def agreed(panels, checks, original):
    """Tie compression evidence to an exact parent, image sequence and stream."""
    by_name = {r['trial']: r for r in panels}
    last = {}
    expected = set()
    for row in panels:
        if row['session'] != 'continuation' or row['phase'] not in ('formatting', 'algorithmic'):
            continue
        key = row['trial']
        expected.add(key)
        parent = by_name[row['parent']]
        pair = [parent['policy_sha256'], row['policy_sha256']]
        observed = checks[key]
        extra = key not in ('U01', 'U02')
        require(set(observed) == ({'core', 'opening', 'supplement'} if extra else {'core', 'opening'}),
                'missing replay collection')
        for kind, p in observed.items():
            require(p['policy_sha256'] == pair and p['different'] == 0
                    and len(p['rows']) == 2 and p['rows'][0] == p['rows'][1] > 0,
                    'mismatched command rows')
            if kind == 'opening':
                require(p['frames'] == p['decisions'] == 240 and p['compared_calls'] == 480
                        and p['output_sha256'] == [report.digest(p['common_output_sha256'])]*2
                        and p['ended'] == [0,0] and p['corpus_sha256'] == original['opening'],
                        'mismatched opening plans')
                stamp = p['output_sha256'][0]
            else:
                inventory = p['per_task']
                require(p['corpus_sha256'] == original[kind]
                        and len(p['command_sha256']) == 2
                        and report.digest(p['command_sha256'][0]) == p['command_sha256'][1]
                        and p['total'] == (511 if kind == 'core' else 138)
                        and 0 <= p['complete'] <= p['total'] <= p['compared_calls'] <= p['frames']
                        and 0 < len(inventory) <= 12 and inventory.keys() <= set(TASK_NAMES)
                        and (kind != 'core' or sorted(inventory) == TASK_NAMES)
                        and sum(x['total'] for x in inventory.values()) == p['total']
                        and all(x['total'] > 0 and x['different'] == 0 for x in inventory.values()),
                        'mismatched stream proof')
                stamp = p['command_sha256'][0]
            signature = stamp, p['compared_calls'], p['rows'][0]
            for h in pair:
                require(last.setdefault((h,kind), signature) == signature, 'inconsistent replay')
    require(expected == checks.keys(), 'unexpected comparison')


def histories():
    return [json.loads(s) for s in HISTORY.read_text().splitlines()]


def verify(study, prior=None):
    old = histories() if prior is None else prior
    rows = combined(old, study['continuation'])
    panels = chain(rows, study['branches'])
    require(study['summary'] == totals(rows) and study['frontier'] == list(frontier(panels))
            and study['complete_frontier'] == list(frontier(panels, complete_only=True)),
            'inconsistent cost or frontier')
    agreed(panels, study['checks'], CORPORA)
    return panels


CORPORA = {
    'opening': '3e4ae539db183090938d356e567f5241f27d0e2918205e71a7def01ddb2f3127',
    'core': '75d4a12e1e66856f0b1def8deb2adeaec751378ac4d2a4c01eb39faa6cee24a3',
    'supplement': '3ddb79720fe496f04237152c45c408a412dad3bef144c28de8e93aea6197dd90',
}


def export(folder):
    continuation = attest(folder)
    rows = combined(histories(), continuation)
    parents = read(folder/'parents.json')
    wanted = {r['trial'] for r in continuation}
    branches = {k:v for k,v in parents.items() if k in wanted}
    panels = chain(rows, branches)
    checks = {}
    for r in panels:
        if r['session'] != 'continuation' or r['phase'] not in ('algorithmic','formatting'):
            continue
        k = r['trial']
        label = 'u01-raw' if k == 'U01' else k.lower()
        def load(suffix=''):
            return read(folder/'comparisons'/(label+suffix+'.json'))
        first = load('-opening')
        names = ('frames','decisions','compared_calls','different','rows','policy_sha256',
                 'output_sha256','common_output_sha256','corpus_sha256','ended')
        item = dict(core=report.comparison(load()), opening={v:first[v] for v in names})
        if k not in ('U01','U02'):
            item['supplement'] = report.comparison(load('-supplement'))
        checks[k] = item
    study = dict(continuation=continuation, branches=branches, checks=checks,
                 frontier=list(frontier(panels)), summary=totals(rows),
                 complete_frontier=list(frontier(panels, complete_only=True)))
    verify(study)
    return study


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path, help='private clean continuation folder')
    parser.add_argument('--output', type=Path, default=ROOT/'docs/study.json')
    cli = parser.parse_args()
    if cli.export:
        proof = export(cli.export)
        cli.output.write_text(json.dumps(proof, sort_keys=False, allow_nan=False, separators=(',',':'))+'\n')
    proof = read(cli.output)
    panels = verify(proof)
    print(len(panels), 'full practice checks,', proof['summary'])
    for p in proof['frontier']:
        print(' + '.join(p['names']), p['size'], 'bytes,', p['wins'], '/', 240*p['n'], 'including', p['missing'], 'missing')
