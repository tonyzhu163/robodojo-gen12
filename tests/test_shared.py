"""CPU invariants of the shared geometry and motion checkpoint."""
from hashlib import sha256
from pathlib import Path
import runpy
import unittest

import numpy as np


root = Path(__file__).resolve().parents[1] / 'reference'
source = root / 'shared.py'
policy = runpy.run_path(str(source))
before = runpy.run_path(str(root / 'choices.py'))


class Shared(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(source.stat().st_size, 122555)
        self.assertEqual(sha256(source.read_bytes()).hexdigest(),
                         'b85438ca28a1af148aa5e8e388447c95b788bcb97ff9dc65ae4f25bbb4a005db')

    def test_abandon_incomplete_path(self):
        m = policy['Motion']('transfer')
        m.park()
        anchor, count = m.q.copy(), m.spent
        q = policy['REST']
        for bad in (None, (None,q[1]), (q[0],None)):
            m(q[0],5,-1)
            m(bad,6)
            self.assertIsNone(m.q)
            self.assertIsNone(m.park())
            np.testing.assert_array_equal(m.q,anchor)
            self.assertEqual((m.moves,m.spent),([],count))
        m(q[0],5,-1)
        self.assertIsNone(m.take(reserve=[(None,10,1)]))
        np.testing.assert_array_equal(m.q,anchor)
        self.assertEqual((m.moves,m.spent),([],count))
        other = policy['Motion']('other')
        other.park()
        self.assertEqual(m.take([(q,10)]),other.take([(q,10)]))

    def test_reserve_is_checked_but_not_emitted(self):
        m = policy['Motion']('carry')
        q = policy['REST'].copy()
        q[1,0] = .75
        prefix, reserve = [(q,1)], [(policy['REST'],9)]
        self.assertIsNone(m.take(prefix,limit=16,reserve=reserve))
        self.assertEqual((m.spent,m.moves),(0,[]))
        np.testing.assert_array_equal(m.q,policy['REST'])
        issued = np.array(m.take(prefix,limit=17,reserve=reserve))
        self.assertEqual(issued.shape,(8,14))
        np.testing.assert_array_equal(issued[-1],q.ravel())
        np.testing.assert_array_equal(m.anchor,q)
        self.assertEqual(m.spent,8)
        self.assertIsNone(m.take(reserve,limit=16))
        np.testing.assert_array_equal(m.q,q)
        self.assertEqual(len(m.take(reserve,limit=17)),9)
        self.assertEqual(m.spent,17)

    def test_transfer_matches_both_arms(self):
        old = before['Motion']()
        new = policy['Motion']('place')
        self.assertEqual(old.park(),new.park())
        n = new.spent
        for side in (-1,1):
            a,b = (.16*side,-.14,.04,0),(.08*side,-.15,.04,0)
            self.assertIsNone(new.transfer(a,b,.1))
            self.assertEqual(new.spent,n)
            self.assertEqual(old.transfer(a,b,.037,pace=1.2),side)
            q = new.transfer(a,b,.037,pace=1.2)
            self.assertEqual(np.asarray(q).tobytes(),np.asarray(old.park()).tobytes())
            n += len(q)
            self.assertEqual(new.spent,n)

    def test_episode_isolation(self):
        first,second = map(policy['Motion'],['one','two'])
        initial = policy['REST'].copy()
        first.park()
        first(initial[0],12,-1)
        self.assertEqual((second.text,second.spent,second.moves),('two',0,[]))
        np.testing.assert_array_equal(second.q,initial)
        second.park()
        self.assertEqual(len(first.moves),12)
        np.testing.assert_array_equal(first.q[0],initial[0])
        np.testing.assert_array_equal(policy['REST'],initial)

    def test_camera_basis_and_profile(self):
        for a in (-3.,-.25,0.,1.,2.7):
            x,y = policy['axes'](a)
            r = np.array([x,y])
            np.testing.assert_allclose(r@r.T,np.eye(2),rtol=0,atol=4e-16)
            self.assertAlmostEqual(np.linalg.det(r),1.)
            p = np.float32([3*x+y,3*x-y,-3*x-y,-3*x+y])
            for turn in [-90.,90.,1.,-1.]:
                _,length,width,angle = policy['long_side'](p,turn)
                self.assertAlmostEqual(length,6.,places=5)
                self.assertAlmostEqual(width,2.,places=5)
                # The -1 convention gives the orthogonal gripping axis.
                axis = y if turn == -1 else x
                self.assertAlmostEqual(abs(axis@policy['heading'](angle)),1.,places=6)
        shell = np.int32([[0,0],[4,0],[4,4],[2,2],[0,4]])
        self.assertEqual(policy['notches'](shell[:3]),[])
        for ordered in [False,True]:
            defect = policy['notches'](shell,ordered)
            self.assertEqual(defect.tolist(),[[2,4,3,512]])


if __name__ == '__main__':
    unittest.main()
