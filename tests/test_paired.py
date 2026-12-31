"""Practice resampling uses layout pairs and exact repeated sources."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import paired


def panel(name,outcomes):
    return dict(trial=name,policy_sha256=name[0]*64,
                bits=dict.fromkeys(paired.study.TASK_NAMES,outcomes),
                layout_sha256=dict.fromkeys(paired.study.TASK_NAMES,'1'*64))


class Paired(unittest.TestCase):
    def test_quantiles(self):
        for x,y in [([0,0],[1]),([-2,-1,1],[2,2,3]),([-1,0,2,3],[0,5])]:
            sums = sorted(sum(a)+sum(b) for a in product(x,repeat=len(x))
                          for b in product(y,repeat=len(y)))
            want = tuple(sums[(p*len(sums)-1)//40] for p in (1,39))
            self.assertEqual(paired.quantiles([x,y]),want)

    def test_tied_total(self):
        before = panel('a','10'*10)
        after = panel('b','01'*10)
        counts,totals,(delta,lo,hi) = paired.pair([before],[after])
        self.assertEqual(totals,[120,120,120,120,0])
        self.assertEqual(delta,0)
        self.assertLess(lo,0)
        self.assertEqual(hi,-lo)

    def test_clustered(self):
        a = panel('a','1'*20)
        b = panel('b','0'*20)
        r = panel('br','1'*20)
        group = paired.select([a,b,r],'b',True)
        self.assertEqual(group,[b,r])
        self.assertEqual(paired.select([a,b,r],'br',False),[r])
        counts,totals,interval = paired.pair([a],group)
        self.assertEqual(counts,[[20,20,0,20,0]]*12)
        self.assertEqual(interval,(-120.,)*3)
        self.assertEqual(paired.pair(group,[a])[-1],(120.,)*3)
        # A missing outcome never drops a layout or earns success.
        b['bits'][paired.study.TASK_NAMES[0]] = '-'*20
        self.assertEqual(paired.pair(group,[a])[1],[240,240,240,0,20])
        self.assertIn('20 and 40 scheduled',paired.describe([a],group))

    def test_invalid_pairing(self):
        a,b = panel('a','0'*20),panel('b','1'*20)
        with self.assertRaises(ValueError):
            paired.select([a,b],'absent',False)
        for groups in (([],[a]),([a],[a]),([a,b],[panel('c','1'*20)])):
            with self.assertRaises(ValueError):
                paired.pair(*groups)
        for field,value in [('bits','0'),('bits','1'*19+'?'),('layout_sha256','2'*64)]:
            other = deepcopy(b)
            other[field][paired.study.TASK_NAMES[-1]] = value
            with self.assertRaises(ValueError):
                paired.pair([a],[other])


if __name__=='__main__':
    unittest.main()
