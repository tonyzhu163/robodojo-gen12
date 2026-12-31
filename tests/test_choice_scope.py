"""Scope counts distinguish changed commands from functions merely entered."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import choice_scope as scope


class TestScope(unittest.TestCase):
    def test_first_difference(self):
        # A numeric unit test of the comparator. No scene or policy input.
        calls = [{'instruction':'a'}]*3
        rows = [[0.]*14]
        one = scope.replay.commands(rows,1)
        frames = [np.array([]),np.array([]),None]
        for expr,want in [('[],None','end'), ('[[0.]*14]*2,1','length'), ('[[1.]*14],1','value')]:
            code = compile('def policy(x,y,z):\n    assert not x.flags.writeable\n'
                           '    if z is None:return [[0.]*14],1\n    return '+expr,'<test>','exec')
            self.assertEqual(scope.compare(code,frames,calls,[one]*3),want)
            self.assertTrue(frames[0].flags.writeable)
        same = compile('def policy(x,y,z):return [[0.]*14],1','<test>','exec')
        self.assertEqual(scope.compare(same,frames,calls[:2],[one]*2),'equal')
        with self.assertRaises(ValueError):
            scope.compare(same,frames,calls,[one]*2)

    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError,'source mismatch'):
            list(scope.alternatives(b''))

    def test_counts(self):
        data = scope.replay.parse(scope.replay.regular(root/'docs/choice-scope.json'))
        self.assertEqual(set(data['changes']),set(scope.CHANGES))
        self.assertEqual(data['source'],scope.RAW)
        self.assertEqual(data['stream'],scope.STREAM)
        self.assertEqual(data['totals'],{k:v['equal'] for k,v in data['changes']['control'].items()})
        self.assertEqual(sum(data['totals'].values()),511)
        for rows in data['changes'].values():
            self.assertTrue(rows)
            for k,row in rows.items():
                self.assertEqual(set(row),set(scope.TYPES))
                self.assertLessEqual(sum(row.values()),data['totals'][k])

    def test_reject_inconsistent_counts(self):
        raw = scope.replay.regular(root/'reference/final.py')
        data = scope.replay.parse(scope.replay.regular(root/'docs/choice-scope.json'))
        profile = scope.replay.parse(scope.replay.regular(root/'docs/decisions.json'))['w03']
        scope.validate(raw,profile,data)
        for key in ('first support','first arm','control','ignore footprint','no smoothing'):
            bad = deepcopy(data)
            counts = next(iter(bad['changes'][key].values()))
            counts['value'] += 1000
            with self.assertRaises(ValueError):
                scope.validate(raw,profile,bad)
        for name,number in [('control',1),('no smoothing',21),('first arm',-1)]:
            bad = deepcopy(data)
            bad['opening']['changed'][name]['push_T'] = number
            with self.assertRaises(ValueError):
                scope.validate(raw,profile,bad)
        for name in ('stream','corpus','tests'):
            bad = deepcopy(data)
            bad[name] = {}
            with self.assertRaises(ValueError):
                scope.validate(raw,profile,bad)


if __name__=='__main__':
    unittest.main()
