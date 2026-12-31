"""Portable checks for the scope and meaning of reuse measurements."""
import copy
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import decisions


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((root/'docs/decisions.json').read_bytes())
        cls.program = decisions.build('v02')

    def test_counts(self):
        self.assertTrue(set(('u02','u03','v02','w01','w03')) == self.data.keys())
        self.assertEqual(decisions.verify(*self.program,self.data['v02']),66)
        for tag,shared,width in [('u02',82,8282),('u03',113,8799),('v02',114,9656),
                                 ('w01',114,9749),('w03',104,9265)]:
            p = self.data[tag]
            self.assertEqual(p['residual']['shared_lines'],shared)
            self.assertEqual(p['cost']['shared'],width)
            self.assertEqual(sum(p['cost'].values()),p['compact'])
            self.assertNotIn('Motion.take',p['decisions'])
            self.assertNotIn('policy',p['decisions'])
            self.assertNotIn('xy',p['decisions'])
        self.assertEqual(self.data['u03']['command_sha256'],self.data['v02']['command_sha256'])
        self.assertNotEqual(self.data['u02']['command_sha256'],self.data['v02']['command_sha256'])

    def test_latest_sources(self):
        for stage in ('w01','w03'):
            self.assertIsInstance(decisions.verify(*decisions.build(stage),self.data[stage]),int)
        self.assertEqual(self.data['w01']['command_sha256'],self.data['w03']['command_sha256'])
        self.assertNotEqual(self.data['v02']['command_sha256'],self.data['w03']['command_sha256'])
        latest = self.data['w03']
        self.assertEqual(len(latest['reach']['Motion.take']),12)
        self.assertEqual({key:len(item['tasks']) for key,item in latest['decisions'].items()},
                         {'Motion.transfer':4,'pick_path':5,'group':3,'supports':4,'stack':2,'arrange':2})
        self.assertEqual(latest['compact_sha256'],
                         json.loads((root/'official/freeze.json').read_bytes())['files']['policy.py'])

    def test_named_rules(self):
        p = self.data['v02']
        self.assertEqual(len(p['decisions']['supports']['tasks']),4)
        self.assertEqual(len(p['decisions']['group']['tasks']),3)
        self.assertIn('pack_objects_into_box',p['reach']['pick_path'])
        self.assertNotIn('pack_objects_into_box',p['reach']['Motion.transfer'])

    def test_lambda_spans(self):
        raw = b'def apply(x):return x*x\ndef policy(x):return apply(x)\n'
        compact = b'v=lambda a:a.max()\na=lambda x:x*x\ndef policy(x):return a(x)\n'
        site = [[1,'a']]
        m = dict(module={'apply':'a'}, expressions=site)
        lengths = decisions.sizes(raw,compact,m)
        self.assertEqual(lengths['apply'],(1,len(b'a=lambda x:x*x\n')))
        self.assertEqual(len(compact)-sum(d for i,d in lengths.values()),len(b'v=lambda a:a.max()\n'))
        for bad in ([], [[0,'v']], [[1,'b']], [[2,'policy']], [[True,'a']], [[1.0,'a']], site*2, site+[[3,'a']]):
            with self.assertRaises(ValueError):
                decisions.sizes(raw,compact,dict(m,expressions=bad))

        for bad in (compact.replace(b'\na=',b';a='),
                    compact.replace(b'x*x\n',b'x*x;w=1\n')):
            with self.assertRaisesRegex(ValueError,'shares a line'):
                decisions.sizes(raw,bad,m)
        with self.assertRaisesRegex(ValueError,'escaping helper'):
            decisions.sizes(raw,compact.replace(b'return a(x)',b'return a'),m)
        with self.assertRaisesRegex(ValueError,'escaping helper'):
            list(decisions.functions(b'policy=lambda x:x\ndef f(x):return policy(x)\n',[[0,'policy']]))

    def test_helper_costs(self):
        stats = decisions.excluded(['middle','hand_rays','change_window','box_frame','group'])
        self.assertEqual(stats,{'middle','hand_rays','change_window','box_frame'})

    def test_bad_record(self):
        for group,key,value in [('reach','group',['push_T']),('reach','pick_path',['unknown']),
                                ('residual','shared_lines',1000),('cost','shared',1),
                                ('lines','token_bytes',0),('decisions','supports',{})]:
            p = copy.deepcopy(self.data['v02'])
            p[group][key]=value
            with self.subTest(group=group,key=key),self.assertRaises((ValueError,KeyError)):
                decisions.verify(*self.program,p)

    def test_renamed(self):
        raw,mini,meta = self.program
        other = copy.deepcopy(meta)
        other['module']['group'] = 'wrong'
        with self.assertRaises(ValueError):
            decisions.sizes(raw,mini,other)


if __name__=='__main__':
    unittest.main()
