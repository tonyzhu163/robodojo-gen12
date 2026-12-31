"""CPU command screening using the physical link chain. No simulator labels."""
from itertools import product
import unittest
import numpy as np
from test_geometry import forward,project
from reference.consolidated import Motion, CLEAR, REST, uv

class Control(unittest.TestCase):
    def test_park(self):
        a,b=Motion(),Motion()
        q=np.asarray(a.park()).reshape(-1,2,7)
        np.testing.assert_allclose(q[-1],CLEAR)
        self.assertEqual(len(a.take()),0)
        for i,s in enumerate((-1,1)):
            for width in (-.044,.044):
                p,tool,axis=forward(s,q[-1,i])
                u,v=project(p+width*axis)
                self.assertTrue(u<0 or u>=640)
                np.testing.assert_allclose(uv(*(p+width*axis)),[u,v])
        np.testing.assert_array_equal(b.q,REST)
        np.testing.assert_allclose(a.park(True)[-1],REST.ravel(),atol=1e-12)

    def test_rejection(self):
        m=Motion()
        self.assertFalse(m.transfer((0,0,.03,0),(0,1.4,.02,0),.035))
        self.assertFalse(m.transfer((0,0,.03,0),(0,.2,.02,0),.1))
        self.assertEqual(m.take(),[])
        np.testing.assert_array_equal(m.q,REST)

    def test_table_clearance(self):
        ok=0
        for s,x,y,w in product((-1,1),(-.15,0,.12,.21,.34,.4),
                               (-.23,-.12,-.06,0,.04,.1,.16),(0,.8,1.57)):
            m=Motion()
            m.park()
            sel=m.transfer((x*s,y,.019,w),(s*.11,-.16,.055,0),.036,side=s)
            if not sel:
                self.assertFalse(m.moves)
                continue
            ok+=1
            q=np.asarray(m.park()).reshape(-1,2,7)
            self.assertTrue(np.isfinite(q).all())
            self.assertTrue((abs(np.diff(q[:,:,:6],axis=0))<=.151).all())
            self.assertTrue(((q[:,:,6]>=0)&(q[:,:,6]<=1)).all())
            for cmd in q[:,int(s>0)]:
                p,axis,lateral=forward(s,cmd)
                h=p[2]+.01257*axis[2]-abs(lateral[2])*(max(0,.054*cmd[6]-.01)+.002)
                self.assertGreater(h,0)
        self.assertGreater(ok,210)
        print(f'{ok}/252 feasible paths')
