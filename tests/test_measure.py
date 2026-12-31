import numpy as np
import unittest
from test_geometry import forward
from reference.consolidated import orient

class Frames(unittest.TestCase):
    def test_tool_axes(self):
        rng=np.random.default_rng(0)
        n=0
        for s in (-1,1):
            for _ in range(1000):
                a=rng.uniform([-.43,-.24,.01],[.43,.08,.30])
                t,g,_=np.linalg.qr(rng.normal(size=(3,3)))[0].T
                q=orient(s,a,t,g,.5)
                if q is None:continue
                p,u,v=forward(s,q)
                np.testing.assert_allclose(p,a,atol=8e-6)
                np.testing.assert_allclose([u,v],[t,g],atol=3e-5)
                n+=1
        print('Verified full orientation',n)
        self.assertGreater(n,600)
