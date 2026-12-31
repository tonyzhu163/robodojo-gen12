"""Behavior changes from shared.py. These are algebra checks, not scored scenes."""
import ast
from hashlib import sha256
from pathlib import Path
import runpy
import unittest

import numpy as np

D = Path(__file__).resolve().parents[1]/'reference'
path = D/'next.py'
start = runpy.run_path(str(D/'shared.py'))
next_policy = runpy.run_path(str(path))


class Behavior(unittest.TestCase):
    def test_source(self):
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), '686bbc888f9fe2519bb106b659d0803120eaf21449c57f1cab194fdaeba5b673')
        self.assertEqual(path.stat().st_size, 121912)
        def entries(filename):
            return {f.name:ast.dump(f) for f in ast.parse(filename.read_bytes()).body
                    if isinstance(f,(ast.ClassDef,ast.FunctionDef))}
        before,after = entries(D/'shared.py'),entries(path)
        changed = {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}
        self.assertEqual(changed, {'Motion','blocks','hang','mug_overfly','mug_plan','mug_pose'})

    def test_motion(self):
        for which in (0,1):
            for g in (.125,.4,.72):
                old,new = [impl['Motion']('carry') for impl in (start,next_policy)]
                last = start['REST'].copy()
                # Test two chunks including the boundary after a grip.
                for opening in [g,1.]:
                    q = last.copy()
                    q[which] = [.43*opening,.28,.19,.37,.21,.11,opening]
                    tip = q.copy()
                    tip[which,3] += .20
                    side = 2*which-1
                    queued = [(q,6),(tip[which],7,side)]
                    a,b = [np.asarray(m.take(queued)).reshape(-1,2,7) for m in (old,new)]
                    np.testing.assert_array_equal(a[-1], b[-1])
                    np.testing.assert_array_equal(a[...,6], b[...,6])
                    self.assertEqual(old.spent, new.spent)
                    whole = np.concatenate((last[None,:,:],a))
                    want = a.copy()
                    if (whole[:,:,6]<.4).any():
                        want[:-1,:,:6] += np.diff(whole[:,:,:6],2,axis=0)/4
                    self.assertEqual(want.tobytes(),b.tobytes())
                    if g == .125 and opening == g:
                        self.assertNotEqual(a.tobytes(), b.tobytes())
                    last = tip

    def test_reserved_plan(self):
        # A failed, too-long or infeasible path must not contaminate the
        # anchor, trigger smoothing in the next path or consume ticks.
        m = next_policy['Motion']('carry')
        q = next_policy['CLEAR'].copy()
        q[:,6] = .15
        self.assertIsNone(m.take([(q,16)],limit=17,reserve=[(q,3)]))
        self.assertIsNone(m.take([(q,9)],reserve=[(None,1,1)]))
        self.assertEqual((m.moves,m.spent),([],0))
        self.assertEqual(m.park(),next_policy['Motion']('fresh').park())

    def test_single_aperture_fallback(self):
        # Both missing rays and a single visual ray leave depth unmeasured.
        for implementation in (start, next_policy):
            pair=implementation['mug_pair']
            for rays in ([],[(np.array([.08,.04]),np.zeros(2),1.)]):
                self.assertFalse(pair(.08,.04,rays)[2])


if __name__=='__main__':
    unittest.main()
