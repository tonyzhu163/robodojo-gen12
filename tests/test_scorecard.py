"""Guardrails for joining the clean report to the shipped release."""
import copy
from hashlib import sha256
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import scorecard as sc


class Scorecard(unittest.TestCase):
    def setUp(self):
        # Exercise report joins on the archived compact repeat only.
        # These rows never enter the study or any success calculation.
        self.raw = (root/'reference/initial-freeze.json').read_bytes()
        rows = sc.study.chain(sc.study.histories(),{})
        self.mock = []
        for name,source in zip(sc.CONTROLS+sc.LAST,rows[-7:],strict=True):
            self.mock.append(dict(copy.deepcopy(source),trial=name))
        for name,phase,parent,r in zip(sc.LAST,('expand','algorithmic','formatting','repeat'),
                                      ('H07','W01','W02','W03'),self.mock[-4:],strict=True):
            r.update(phase=phase,parent=parent)
        self.mock[-1]['commit_sha'] = self.mock[-2]['commit_sha']

    def test_join(self):
        rows = sc.panel_checks(self.mock,self.raw)
        self.assertEqual(set(rows),set(sc.CONTROLS+sc.LAST))
        self.assertEqual(sc.guard(rows['W03'],rows)[0],
                         sum(rows['W03']['per_task'][k] for k in sc.WATCH))
        self.assertEqual(len(sc.WATCH),7)
        with self.assertRaises(ValueError):
            sc.panel_checks(self.mock,self.raw+b' ')
        for key,value in [('num_envs',20),('eval_num',25),('seed',1),('trace',True),
                          ('parent','W01'),('phase','expand'),('commit_sha','f'*40),
                          ('policy_bytes',99999)]:
            bad = copy.deepcopy(self.mock)
            bad[-1][key] = value
            with self.subTest(key=key),self.assertRaises(ValueError):
                sc.panel_checks(bad,self.raw)
        bad = copy.deepcopy(self.mock)
        bad[-2]['jobs']['1']['freeze_sha256'] = sha256(b'wrong').hexdigest()
        with self.assertRaises(ValueError):
            sc.panel_checks(bad,self.raw)

    def test_task_slot_classes(self):
        make = ('Full 08','Full 09','H07','H07R')+sc.LAST
        rows = {k:copy.deepcopy(self.mock[-1]) for k in make}
        for name in sc.study.TASK_NAMES:
            rows['W03']['bits'][name] = '1111'+'0'*16
            rows['W03R']['bits'][name] = '110-1'+'0'*15
        rendered = sc.task_grid(rows)
        self.assertEqual(rendered.count(' | 2 | 2 | 1 |'),12)
        self.assertTrue(rendered.endswith(' | 24 | 24 | 12 |'))

    def test_guard_boundary(self):
        rows = sc.panel_checks(self.mock,self.raw)
        p = copy.deepcopy(rows['W03'])
        target = 'stack_blocks'
        floor = min(rows[k]['per_task'][target] for k in sc.CONTROLS)
        for drop in (3,4):
            p['per_task'][target] = floor-drop
            self.assertEqual(target in sc.guard(p,rows)[1],drop>=4)

    def test_regression_groups(self):
        by = sc.panel_checks(self.mock,self.raw)
        row = sc.safety_row('W03',by)
        self.assertEqual(sum(row[2:5]),row[1])
        self.assertEqual(row[1:6],[179,133,26,20,0])
        del by['W03']['per_task']['make_toast']
        with self.assertRaises(ValueError):
            sc.safety_row('W03',by)

    def test_archived_repeat_flip_count(self):
        a,b = self.mock[-2:]
        counts,totals,_ = sc.paired.pair([a],[b])
        self.assertEqual(sum(totals[2:4]),33)
        self.assertEqual(sum(row[1]-row[0] for row in counts),-7)

    def test_transport_frozen_across_edits(self):
        by = sc.panel_checks(self.mock,self.raw)
        # Use only the two historical freeze-matched rows to isolate this check.
        checked = {k:copy.deepcopy(by['W03']) for k in sc.LAST}
        sc.confirm_transport(checked,self.raw)
        for field,value in [('policy_sha256','a'*64),('policy_bytes',1),('jobs',{})]:
            bad = copy.deepcopy(checked)
            bad['W01'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                sc.confirm_transport(bad,self.raw)
        raw = self.raw.replace(b'pyproject.toml',b'changed.toml')
        with self.assertRaises(ValueError):
            sc.confirm_transport(checked,raw)

    def test_unused_frames_do_not_count_as_matched_calls(self):
        left = dict(total=2,compared_calls=12,frames=15,different=0)
        right = dict(total=1,compared_calls=8,frames=9,different=0)
        pair = dict(core=left,supplement=right,opening=dict(frames=240,compared_calls=480))
        text = sc.replay_coverage(pair)
        self.assertIn('20 calls out of 24 recorded frames',text)
        self.assertIn('remaining 4 frames',text)
        for field,value in [('compared_calls',16),('compared_calls',1),('different',1)]:
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):
                sc.replay_coverage({**pair,'core':{**left,field:value}})

    def test_replay_coverage(self):
        task = sc.study.TASK_NAMES[0]
        a = dict(core=dict(total=3,complete=2,per_task={task:dict(total=3,complete=2)}),
                 supplement=dict(total=0,complete=0,per_task={}),opening={'frames':240})
        b = copy.deepcopy(a)
        data = {'W02':a, 'W03':b}
        self.assertTrue(sc.replay_table(data).endswith('| **Total** | 3 | 0 | 2 | 1 |'))
        b['core']['complete'] = 1
        with self.assertRaises(ValueError):
            sc.replay_table(data)
        a['core']['complete'] = 1
        with self.assertRaises(ValueError):
            sc.replay_table(data)

    def test_extra_practice(self):
        old,new = self.mock[-2:]
        table = {'Full 08':old,'Full 09':new,'W03':old,'W03R':new}
        short = [dict(eval_num=2,bits={'push_T':'1-'},reported=1,scheduled=2),
                 dict(eval_num=10,bits={'push_T':'0010111100'},reported=10,scheduled=10)]
        result = sc.pilot_groups(short,table)
        self.assertIn('| 1–3 | 36 | 5 | 4 |',result)
        self.assertIn('| 4–10 | 84 | 7 | 7 |',result)
        self.assertIn('| 11–20 | 120 | 0 | 0 |',result)
        short[1]['reported'] = 9
        with self.assertRaises(ValueError):
            sc.pilot_groups(short,table)

    def test_two_by_two_repeats(self):
        rows = {}
        for k,bits in zip(['Full 08','Full 09','W03','W03R'],
                          ['11-0','1010','0011','0-11'],strict=True):
            rows[k] = dict(bits={t:bits+'0'*16 for t in sc.study.TASK_NAMES},
                           successes=bits.count('1')*12)
        result = sc.repeat_transitions(rows)
        self.assertIn('| 2 / 2 | 12 | 0 | 0 | 12 |',result)
        self.assertIn('| 0 / 2 | 192 | 0 | 12 | 204 |',result)
        self.assertIn('| 1 / 2 | 12 | 0 | 12 | 24 |',result)
        rows['W03R']['successes'] += 1
        with self.assertRaises(ValueError):
            sc.repeat_transitions(rows)

    def test_position_sensitivity(self):
        samples = {k:'1'*20 for k in sc.study.TASK_NAMES}
        a,b = list(samples)[:2]
        samples[a] = '1'*3+'0'*17
        baseline = dict(bits=samples.copy())
        repeated = dict(bits={**samples,b:'-'*10+'1'*10})
        self.assertEqual(sc.position_gap('first',[baseline]),
                         ['first','+8.3',1,11,0,'+0.0 to +9.1'])
        self.assertEqual(sc.position_gap('paired',[baseline,repeated]),
                         ['paired','+4.2',1,10,1,'-4.5 to +9.1'])
        repeated['bits'][b] = '1'*19
        with self.assertRaises(ValueError):
            sc.position_gap('short',[repeated])

    def test_table(self):
        self.assertIn('| a | 1 |',sc.table(['A','B'],[['a',1]]))
        with self.assertRaises(ValueError):
            sc.table(['A'],[['a',1]])


if __name__=='__main__':
    unittest.main()
