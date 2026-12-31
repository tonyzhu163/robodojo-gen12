"""Geometric invariants of the combined behavior checkpoint, offline only."""
from hashlib import sha256
from itertools import combinations
from math import hypot
from pathlib import Path
import runpy
import unittest

import numpy as np

root = Path(__file__).resolve().parents[1]
file = root/'reference/choices.py'
policy = runpy.run_path(str(file))


class Choices(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(sha256(file.read_bytes()).hexdigest(),
                         'fa4625ad71e666601f7e0d960fc308756a0bc6d5320a934b45d66a5612a0a507')
        self.assertEqual(file.stat().st_size, 131434)

    def test_scale_with_conflicting_detections(self):
        # A duplicated silhouette cannot fill two places in a group.
        triple = [(0.,0.,.04,1),(.10,0.,.04,1),(.22,0.,.04,1)]
        sequence = [(i*.15,0.,.12-.02*i,1) for i in range(5)]
        for points in [triple, sequence]:
            n = len(points)
            self.assertFalse(policy['group'](points[:-1]+[points[0]],n)[1])
            trial = points+[(0.,.001,points[0][2],1)]
            for scale in (.5, 1., 2.):
                q = [(x*scale,y*scale,d*scale,a) for x,y,d,a in trial]
                chosen = policy['group'](q,n)[1]
                self.assertEqual(len(chosen),n)
                for u,v in combinations(chosen,2):
                    self.assertGreater(policy['gap_xy'](u,v),.45*(u[2]+v[2]))

    def test_support_bounds(self):
        items = [(.06,.01,-.23),(.085,.09,-.18)]
        for size, offset in [(.05,0.),(.13,.05),(.17,0.)]:
            seen = {}
            for score, (x,y) in policy['supports'](items,size,offset):
                self.assertNotIn((x,y),seen)
                radii = [hypot(x-s*.3,y+.45-offset) for s in (-1,1)]
                slack = .44-max(radii)
                self.assertGreaterEqual(slack,0.)
                gaps = [hypot(x-a,y-b)-(d+size)/2 for d,a,b in items]
                self.assertAlmostEqual(score,min(slack,y+.39-size/2,*gaps),places=14)
                seen[x,y] = score
            self.assertGreater(len(seen),1)
            # The largest footprint has no collision-free point here.
            # A negative margin is meaningful to the caller.
            self.assertEqual(max(seen.values()) > 0, size < .17)
            # A larger reach slack alone cannot defeat a binding collision.
            self.assertLess(min(seen.values()),0)

    def test_bimanual_reflection(self):
        obstacles = [(.05,-.11,-.23),(.12,.02,-.26)]
        original = {(x,y):v for v,(x,y) in policy['supports'](obstacles,.08)}
        mirror = [(s,-x,y) for s,x,y in obstacles]
        reflected = {(-x,y):v for v,(x,y) in policy['supports'](mirror,.08)}
        self.assertEqual(original,reflected)

    def test_tool_reference(self):
        # Moving a grip down the shaft must preserve the working point.
        for yaw in (-3.1,-.9,0.,1.,3.08):
            start=np.array([.13,-.2])
            edge=np.array([-.17,.1])
            tool=(start,yaw,edge,yaw-.265,.09)
            pos,bearing,offset,_=policy['scoop_brush'](tool)
            np.testing.assert_allclose(pos+offset,start+edge,rtol=0,atol=1e-15)
            self.assertAlmostEqual(bearing,yaw)
            self.assertAlmostEqual(np.linalg.norm(pos-start),.018)
            for angle in (0.,.3,1.2):
                turned=policy['broom_turn'](offset,angle)
                self.assertAlmostEqual(np.linalg.norm(turned),np.linalg.norm(offset))


if __name__ == '__main__':
    unittest.main()
