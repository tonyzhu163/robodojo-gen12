"""Portable branch comparisons, expense and replay checks."""
import copy
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import study


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = study.histories()
        cls.panels = study.chain(cls.history, {})
        cls.last = cls.panels[-1]

    def test_ledger(self):
        metrics = study.totals(self.history)
        self.assertEqual(metrics['returned'], self.history[-1]['cumulative_returned'])
        self.assertEqual(metrics['scheduled'], metrics['missing'] + metrics['reported'])
        self.assertAlmostEqual(metrics['seconds']/3600, self.history[-1]['cumulative_gpu_hours'])
        self.assertEqual(len(self.panels), 9)
        self.assertEqual(study.totals(self.panels)['scheduled'], 9*240)
        self.assertEqual(self.last['change'], 0)

    def test_readable_pins(self):
        # A legacy readable panel lacks hashes. Explicitly require them for
        # the newer evidence, and restrict the public output to hashes.
        end = next(i for i,r in enumerate(self.history) if r['mode']=='official-fast')
        rows = copy.deepcopy(self.history[:end+1])
        with self.assertRaisesRegex(ValueError,'missing runtime proof'):
            list(study.report.records(rows, all_official=True))
        jobs = rows[-1]['jobs']
        for key,job in jobs.items():
            job.update(freeze_sha256='c'*64,manifest_sha256=study.digest(key.encode()))
        self.assertEqual(list(study.report.records(rows,all_official=True)),rows)
        traced = dict(self.history[end+1],policy_sha256=rows[-1]['policy_sha256'],
                      policy_bytes=rows[-1]['policy_bytes'])
        self.assertEqual((traced['mode'],traced['phase'],traced['trace']),('dev-fast','expand',True))
        result = list(study.report.records(rows+[traced],all_official=True))
        self.assertEqual(result[-1],traced)
        first = next(iter(jobs.values()))
        first['manifest_sha256'] = 'private/path'
        with self.assertRaisesRegex(ValueError,'invalid digest'):
            list(study.report.records(rows, all_official=True))
        with self.assertRaisesRegex(ValueError,'missing runtime proof'):
            list(study.report.records(self.history,all_official=True))
        self.assertEqual(list(study.report.records(self.history)),self.history)

    def test_branch(self):
        # A new semantic rewrite can start from an earlier readable parent.
        a, b, c = self.panels[-3:]
        d = dict(a, trial='Other', phase='algorithmic', policy_bytes=a['policy_bytes']-1)
        stages = study.chain([a | {'phase':'expand'}, b, c, d], {'Other':a['trial']})
        self.assertEqual(stages[-1]['change'], -1)
        self.assertEqual(stages[-1]['parent'], a['trial'])
        for overrides in [{}, {a['trial']:d['trial']}, {'missing':a['trial']}]:
            with self.assertRaises(ValueError):
                study.chain([a | {'phase':'expand'}, b, c, d], overrides)
        with self.assertRaisesRegex(ValueError, 'different repeat'):
            study.chain(self.history, {c['trial']:a['trial']})

    def test_pooled_frontier(self):
        data = list(study.frontier(self.panels))
        self.assertIn(['Full 08', 'Full 09'], [p['names'] for p in data])
        keep = next(p for p in data if p['n'] == 2)
        self.assertEqual(keep['wins'], 179+172)
        new = dict(self.last, trial='Interrupt', complete=False, missing=20, successes=160)
        pair = [self.last, new]
        point, = study.frontier(pair)
        self.assertEqual((point['n'],point['wins'],point['missing']), (2,332,20))
        point, = study.frontier(pair, complete_only=True)
        self.assertEqual((point['n'],point['wins'],point['missing']), (1,172,0))
        self.assertEqual(list(study.frontier([new], complete_only=True)), [])
        small = dict(new, policy_bytes=1, policy_sha256='b'*64)
        self.assertEqual(list(study.frontier(self.panels+[small]))[0]['names'], ['Interrupt'])
        self.assertEqual(list(study.frontier(self.panels, complete_only=True)),
                         list(study.frontier(self.panels+[small], complete_only=True)))
        # Ties keep both equal-cost programs, a larger tie is dominated.
        def record(n, k):
            return dict(self.last, trial=k, policy_bytes=n, policy_sha256=k*64)
        self.assertEqual(len(list(study.frontier([record(4,'a'),record(4,'b'),record(5,'c')]))), 2)

    def test_public_boundary(self):
        new = copy.deepcopy(self.history[:1])
        new[0]['trial'] = 'New'
        study.combined(self.history, new)
        with self.assertRaisesRegex(ValueError, 'duplicate trial'):
            study.combined(self.history, self.history[:1])
        for extra in [{'unexpected':'private'}, {'seed':1},
                      {'layout_sha256':{t:'1'*64 for t in new[0]['bits']}}]:
            with self.assertRaises(ValueError):
                study.combined(self.history, [dict(new[0], **extra)])

    def test_different_stream(self):
        a, b = self.panels[-4:-2]
        p = next(x for x in json.loads((root/'docs/parity.json').read_bytes())
                 if x['policy_sha256'] == [a['policy_sha256'],b['policy_sha256']])
        first = dict(frames=240, decisions=240, compared_calls=480, different=0, rows=[50,50],
                     ended=[0,0], policy_sha256=p['policy_sha256'], output_sha256=['9'*64]*2,
                     common_output_sha256='9'*64, corpus_sha256=study.CORPORA['opening'])
        rows = [dict(a,session='initial'),dict(b,trial='U01',session='continuation')]
        checks = {'U01':dict(core=p,opening=first)}
        study.agreed(rows,checks,study.CORPORA)
        for k,v in [('different',1),('rows',[10,11]),('corpus_sha256','0'*64),
                    ('policy_sha256',list(reversed(p['policy_sha256']))),
                    ('command_sha256',['1'*64,'2'*64]),('total',0)]:
            with self.assertRaises(ValueError):
                study.agreed(rows,{'U01':dict(core=dict(p,**{k:v}),opening=first)},study.CORPORA)


if __name__ == '__main__':
    unittest.main()
