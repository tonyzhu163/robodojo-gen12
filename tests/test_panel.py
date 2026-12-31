"""Verify the portable comparison, including reports with missing slots."""
import json
import sys
from pathlib import Path
import unittest

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import panel


class Render(unittest.TestCase):
    def setUp(self):
        full = [r for r in map(json.loads,(root/'docs/evidence.jsonl').read_text().splitlines())
                if r['mode']=='official-fast' and r['scheduled']==240]
        self.rows=[dict(r,parent=full[i-1]['trial'] if i else None,
                        complete=not r['missing'] and all(j['status']=='completed' for j in r['jobs'].values()))
                   for i,r in enumerate(full)]
        self.front=[dict(policy_sha256=self.rows[-1]['policy_sha256'])]

    def test_group(self):
        info=panel.data(self.rows,self.front)
        self.assertEqual(len(info['checks']),9)
        self.assertEqual(len(info['tasks']),12)
        p,=[g for g in info['groups'] if g['frontier']]
        self.assertEqual(p['wins'],179+172)
        self.assertEqual(p['names'],['Full 08','Full 09'])
        self.assertEqual(sum(r['missing'] for r in info['checks']),23)

    def test_interruptions(self):
        interrupted=dict(self.rows[-1],trial='Extra',complete=False)
        interrupted['bits']=dict(interrupted['bits'])
        task=panel.ORDER[0]
        wins=interrupted['bits'][task].count('1')
        interrupted['bits'][task]='-'*20
        interrupted['successes']-=wins
        interrupted['missing']=20
        info=panel.data(self.rows+[interrupted],self.front)
        key=self.rows[-1]['policy_sha256']
        a,=[r for r in info['groups'] if r['key']==key]
        b,=[r for r in info['full'] if r['key']==key]
        self.assertEqual((a['count'],a['missing']),(3,20))
        self.assertEqual((b['count'],b['missing']),(2,0))
        self.assertEqual(a['wins']-b['wins'],interrupted['successes'])
        self.assertEqual(sum(p['count'] for p in info['groups']),10)
        self.assertEqual(sum(p['count'] for p in info['full']),7)
        self.assertEqual(sum(p['missing'] for p in info['groups']),43)

    def test_page(self):
        view=panel.render(self.rows,self.front)
        self.assertNotIn('http'+'s://',view)
        self.assertNotIn('fetch(',view)
        self.assertNotIn('DATA_JSON',view)
        self.assertNotIn('<script src=',view)
        raw=view.split('const data=',1)[1].split(';<',1)[0].split(';\n',1)[0]
        self.assertEqual(json.loads(raw),panel.data(self.rows,self.front))

    def test_reject(self):
        bad=self.rows[-1]
        for change in [dict(phase='unknown'),dict(seed=1),dict(trace=True),
                       dict(missing=5),dict(successes=0),dict(trial='<img>'),
                       dict(bits={}),dict(policy_bytes=17)]:
            with self.assertRaises(ValueError):
                panel.data(self.rows[:-1]+[dict(bad,**change)],self.front)
        with self.assertRaises(ValueError):
            panel.data(self.rows,[dict(policy_sha256='0'*64)])


if __name__=='__main__':
    unittest.main()
