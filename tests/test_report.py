"""The portable ledger should round-trip and fail closed when edited."""
import copy
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import report


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(map(json.loads, (root/'docs/evidence.jsonl').read_text().splitlines()))

    def test_rebuild(self):
        rebuilt = list(report.records(self.rows))
        self.assertEqual(self.rows, rebuilt)
        self.assertEqual(report.progress.render(rebuilt) + '\n', (root/'docs/progress.html').read_text())

    def test_remove_private_fields(self):
        r = copy.deepcopy(self.rows[0])
        r['notes'] = r['shared_runtime']['location'] = 'secret'
        r['jobs']['1']['id'] = r['jobs']['1']['name'] = 'secret'
        r['jobs']['secret'] = r['jobs'].pop('1')
        self.assertNotIn('secret', json.dumps(list(report.records([r]))))

    def test_detect_invalid_trials(self):
        for attr, value in [('policy_sha256', '/path'), ('seed', 1), ('reported', 0.5),
                            ('bits', {'bad': '1'}), ('scheduled', 0), ('successes', 999),
                            ('num_envs_mode', 'unknown'), ('jobs', {}), ('phase', 'new')]:
            with self.subTest(attr=attr):
                with self.assertRaises(ValueError):
                    list(report.records([dict(self.rows[0], **{attr: value})]))
        r = next(row for row in self.rows if row['substitutions'])
        with self.assertRaises(ValueError):
            list(report.records([dict(r, substitutions={'make_toast': {'0': True}})]))

    def test_runtime_pins(self):
        row = next(r for r in self.rows if r['phase'] == 'formatting')
        rows = copy.deepcopy(self.rows)
        j = next(r for r in rows if r['phase'] == 'formatting')['jobs']['1']
        self.assertEqual(len(j['freeze_sha256']), 64)
        self.assertEqual(len(j['manifest_sha256']), 64)
        for value in ['path', '0' * 64, None]:
            if value is None:
                del j['freeze_sha256']
            else:
                j['freeze_sha256'] = value
            with self.assertRaisesRegex(ValueError, 'invalid digest|different frozen runtime|missing runtime proof'):
                list(report.records(rows))
        p = row['policy_sha256']
        j = row['jobs']['1']
        pin = dict(files={'policy.py': p, **{str(i): '1'*64 for i in range(12)}},
                   policy_bytes=row['policy_bytes'], checkpoint='rgb-' + p[:16])
        h = j['freeze_sha256']
        layouts = {t: dict(prefix_sha256=row['layout_sha256'][t], count=20) for t in j['tasks']}
        m = dict(freeze_sha256=h, frozen_files=pin['files'], policy_bytes=pin['policy_bytes'],
                 policy_sha256=p, checkpoint=pin['checkpoint'], seed=0, has_random_tasks=False,
                 num_envs_mode='official', num_envs=10, eval_num='20', tasks=j['tasks'],
                 layouts=layouts, shared_runtime=row['shared_runtime'])
        report.sealed_job(m, row, j, pin, h)
        for key, value in [('frozen_files', {}), ('freeze_sha256', '1'*64), ('seed', 2),
                           ('tasks', []), ('layouts', {}), ('num_envs', 1), ('has_random_tasks', True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                report.sealed_job(dict(m, **{key: value}), row, j, pin, h)

    def test_distinct_checkpoints(self):
        # Two compact programs may coexist. A rerun must match its own pin
        # even if a different compact program was evaluated more recently.
        rows = copy.deepcopy(self.rows)
        a, b = rows[-2:]
        self.assertEqual((a['phase'], b['phase']), ('formatting', 'repeat'))
        b['phase'] = 'formatting'
        b['policy_sha256'] = '9'*64
        for job in b['jobs'].values():
            job['freeze_sha256'] = '8'*64
        exported = list(report.records(rows))
        self.assertEqual(exported[-1]['jobs']['1']['freeze_sha256'], '8'*64)
        self.assertEqual(exported[-2]['jobs'], a['jobs'])
        c = copy.deepcopy(a)
        c.update(phase='repeat', trial='First repeat')
        # An earlier digest cannot silently acquire the more recent pin.
        c['jobs']['1']['freeze_sha256'] = '8'*64
        with self.assertRaisesRegex(ValueError, 'different frozen runtime'):
            list(report.records(rows + [c]))
        del c['jobs']['1']['freeze_sha256']
        with self.assertRaisesRegex(ValueError, 'missing runtime proof'):
            list(report.records(rows + [c]))

    def test_traced_observation_is_not_a_checkpoint(self):
        rows = copy.deepcopy(self.rows)
        r = rows[-1]
        r.update(mode='dev-fast', trace=True, phase='observe')
        for j in r['jobs'].values():
            del j['freeze_sha256'], j['manifest_sha256']
        out = list(report.records(rows))
        self.assertEqual(out[-1], r)
        self.assertNotIn('freeze_sha256', out[-1]['jobs']['1'])
        for options in [dict(trace=False), dict(phase='repeat'), dict(phase='confirm'),
                        dict(mode='official-fast', trace=False)]:
            with self.assertRaisesRegex(ValueError, 'missing runtime proof'):
                list(report.records(rows[:-1] + [dict(r, **options)]))
        with self.assertRaisesRegex(ValueError, 'unconfirmed formatting'):
            list(report.records(rows[:-1] + [dict(r, phase='formatting')]))

    def test_comparison(self):
        a = dict(sha256='2'*64, rows=3, calls=2, ended=True)
        e = dict(a=a, b=dict(a), episode='private/push_T/secret', captured=2, complete=True,
                 first_diff=None)
        r = dict(policy_sha256=['0'*64, '1'*64], corpus_sha256='3'*64,
                 total=1, complete=1, frames=2, compared_calls=2, different=0,
                 rows=[3, 3], episodes=[e])
        out = report.comparison(r)
        self.assertNotIn('private', json.dumps(out))
        self.assertNotIn('secret', json.dumps(out))
        self.assertEqual(out['command_sha256'][0], out['command_sha256'][1])
        e['b']['rows'] = 4
        with self.assertRaises(ValueError):
            report.comparison(r)

    def test_live_panels_and_parity(self):
        comparisons = json.loads((root/'docs/parity.json').read_text())
        panels = report.progress.panels(self.rows)
        for index, p in enumerate(panels):
            if p['phase'] not in ('algorithmic', 'formatting'):
                continue
            self.assertGreater(index, 0)
            before = panels[index-1]
            pair = [before['digest'], p['digest']]
            proof = next(t for t in comparisons if t['policy_sha256'] == pair)
            self.assertEqual(proof['different'], 0)
            self.assertGreater(proof['compared_calls'], 0)
            self.assertEqual(proof['rows'][0], proof['rows'][1])
            self.assertEqual(proof['command_sha256'][0], proof['command_sha256'][1])
            self.assertEqual(set(proof['per_task']), set(report.TASKS.values()))


if __name__ == '__main__':
    unittest.main()
