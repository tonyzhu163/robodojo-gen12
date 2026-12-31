"""Rebuild the private Seed-0 development ledger with python -B tools/trials.py RUNS."""
import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = dict(bowls='stack_bowls', push='push_T', pack='pack_objects_into_box',
             fold='fold_clothes', mugs='hang_mugs', sweep='sweep_blocks',
             pour='pour_liquid_into_cup', toast='make_toast',
             numbers='arrange_largest_number', dolls='sort_nesting_dolls_by_size',
             laptop='store_laptop_and_headphones', stack='stack_blocks')
DOJO = 'd419d611ff7c5541be986c43e63420fa70e792c8'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), f'{path}: duplicate JSON key')
        return obj
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)


@cache
def policy(sha):
    require(re.fullmatch('[0-9a-f]{40}', sha), 'expected full commit SHA')
    data = subprocess.check_output(['git', 'show', f'{sha}:official/RGBCode/policy.py'], cwd=ROOT)
    digest = hashlib.sha256(data).hexdigest()
    return dict(commit_sha=sha, policy_bytes=len(data), policy_sha256=digest,
                checkpoint='rgb-' + digest[:16])


def validate(job, manifest, hashes):
    m = manifest
    name, n, mode = job['name'], job['n'], job['mode']
    info = policy(job['sha'])
    require(type(m['policy_bytes']) is int
            and all(m[k] == info[k] for k in ('policy_bytes', 'policy_sha256', 'checkpoint')),
            f'{name}: policy mismatch')
    require(m['shared_runtime']['dojo_commit'] == DOJO, f'{name}: RoboDojo commit')
    require(type(m['seed']) is int and m['seed'] == 0 and m['has_random_tasks'] is False,
            f'{name}: expected clean Seed 0')
    require(type(n) is int and n > 0 and str(n) == str(m['eval_num']), f'{name}: eval_num')
    envs = m['num_envs']
    require(type(envs) is int and envs > 0 and mode in ('dev-fast', 'official-fast'),
            f'{name}: invalid mode or num_envs')
    if mode == 'official-fast':
        require(n == 20 and envs == 10 and not m['num_envs_mode'].startswith('dev'),
                f'{name}: expected 20 episodes, 10 environments')
    keys = m['keys']
    aliases = job['tasks'].split(',')
    require(keys and (keys == aliases or aliases == ['gen12'] and set(keys) == set(TASKS))
            and len(set(keys)) == len(keys) and set(keys) <= TASKS.keys()
            and m['tasks'] == [TASKS[k] for k in keys] and set(m['layouts']) == set(m['tasks']),
            f'{name}: invalid task list')
    for task, layout in m['layouts'].items():
        digest = layout['prefix_sha256']
        require(type(layout['count']) is int and layout['count'] == n
                and re.fullmatch('[0-9a-f]{64}', digest)
                and hashes.setdefault((task, n), digest) == digest,
                f'{name}: layout mismatch for {task}')
    return dict(info, mode=mode, seed=0, eval_num=n, num_envs=envs,
                num_envs_mode=m['num_envs_mode'], shared_runtime=m['shared_runtime'],
                trace=job.get('trace'), launcher_sha=job.get('launch'))


def results(directory, tasks, config, replacements):
    n = config['eval_num']
    result = {task: '-' * n for task in tasks}
    require(isinstance(replacements, dict) and set(replacements) <= set(tasks),
            f'{directory}: invalid replacement task')
    extras = {}
    root = directory/'eval_result'/'RoboDojo'
    expected = f"0_ckpt_name={config['checkpoint']},action_type=joint"
    if not root.exists():
        require(not replacements, f'{directory}: missing replacement evidence')
        return result, extras
    for folder in root.iterdir():
        task = folder.name
        if not folder.is_dir():
            continue
        require(task in result, f'{folder}: unexpected task')
        files = list(folder.rglob('_result.json'))
        require(len(files) <= 1, f'{folder}: duplicate results')
        if not files:
            continue
        path, = files
        parts = path.relative_to(folder).parts
        require(len(parts) == 5 and parts[:3] == ('RGBCode', 'arx_x5', expected),
                f'{path}: wrong robot, seed, checkpoint or action type')
        data = read(path)
        details = data['details']
        require(isinstance(details, dict) and data['eval_time'] == len(details),
                f'{path}: inconsistent details')
        bits = ['-'] * n
        require(len(details) <= n, f'{path}: too many results')
        seen = set()
        for row in details.values():
            i, success = row['layout_id'], row['success']
            require(type(i) is int and i >= 0 and i not in seen,
                    f'{path}: duplicate or invalid layout')
            seen.add(i)
            require(type(success) is bool, f'{path}: expected boolean success')
            if i >= n:
                # A launcher can replace an invalid physics lane with the next
                # layout. Audit every exception and never credit its outcome.
                extras.setdefault(task, {})[i] = success
                continue
            bits[i] = '1' if success else '0'
        result[task] = ''.join(bits)
    require(all(isinstance(ids, list) and all(type(i) is int for i in ids)
                for ids in replacements.values()) and
            replacements == {t: sorted(items) for t, items in extras.items()},
            f'{directory}: unexpected replacement layout')
    return result, extras


def ledger(root):
    jobs = read(root/'jobs.json')
    hashes, allocated, names, trials = {}, set(), set(), set()
    seconds = reported_total = requested_total = returned_total = 0
    for experiment in read(root/'experiments.json'):
        trial, keys = experiment['trial'], experiment['jobs']
        require(trial not in trials and isinstance(keys, list) and keys, f'{trial}: invalid trial')
        trials.add(trial)
        config, bits, receipts = None, {}, {}
        charges = []
        substitutions = {}
        for key in keys:
            job = jobs[key]
            name, ident, charge = job['name'], job['id'], job['charge']
            require(re.fullmatch('[a-zA-Z0-9_-]+', name) and name not in names
                    and ident and ident not in allocated, f'{key}: invalid or duplicate allocation')
            names.add(name)
            allocated.add(ident)
            require(type(charge) in (float, int) and math.isfinite(charge) and charge >= 0,
                    f'{key}: invalid GPU seconds')
            charges.append(charge)
            directory = root/name
            manifest = read(directory/'perf_manifest.json')
            current = validate(job, manifest, hashes)
            require(config is None or current == config, f'{trial}: mixed configs or commits')
            config = current
            require(bits.keys().isdisjoint(manifest['tasks']), f'{trial}: repeated task')
            outcomes, extra = results(directory, manifest['tasks'], config, job.get('replacements', {}))
            bits.update(outcomes)
            substitutions.update(extra)
            receipts[key] = dict(name=name, id=ident, charge_seconds=charge, status=job['status'],
                                 tasks=manifest['tasks'])
        n = config['eval_num']
        counts = {task: s.count('1') for task, s in bits.items()}
        scheduled = len(bits) * n
        missing = sum(s.count('-') for s in bits.values())
        reported = scheduled - missing
        successes = sum(counts.values())
        returned = reported + sum(len(r) for r in substitutions.values())
        returned_total += returned
        # Every selected task has the same scheduled denominator, including missing layouts.
        mean = successes / scheduled
        elapsed = math.fsum(charges)
        seconds += elapsed
        requested_total += scheduled
        reported_total += reported
        yield dict(trial=trial, phase=experiment['phase'], **config, successes=successes,
                   scheduled=scheduled, reported=reported, missing=missing,
                   returned=returned, cumulative_returned=returned_total, substitutions=substitutions,
                   subset_mean=mean, macro=mean if len(bits) == len(TASKS) else None,
                   gpu_hours=elapsed/3600, cumulative_gpu_hours=seconds/3600,
                   cumulative_reported=reported_total, cumulative_scheduled=requested_total,
                   notes=experiment['notes'], jobs=receipts, bits=bits, per_task=counts,
                   layout_sha256={t: hashes[t, n] for t in bits})


def rebuild(root):
    rows = list(ledger(root))
    require(rows, 'no experiments')
    # Validate all receipts before replacing either output.
    columns = [k for k, v in rows[0].items() if not isinstance(v, dict)]
    with (root/'trials.jsonl').open('w', encoding='utf-8') as log, \
            (root/'summary.csv').open('w', encoding='utf-8', newline='') as table:
        writer = csv.DictWriter(table, fieldnames=columns + list(TASKS.values()))
        writer.writeheader()
        for row in rows:
            print(json.dumps(row, sort_keys=True, allow_nan=False), file=log)
            writer.writerow({k: row[k] for k in columns} | row['per_task'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path)
    rebuild(parser.parse_args().runs)
