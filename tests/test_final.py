"""Planner and numeric checks for the final algorithmic compression."""
from copy import deepcopy
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

import numpy as np

root = Path(__file__).resolve().parents[1]/'reference'
old, new = [runpy.run_path(str(root/f))['nest_routes'].__globals__
            for f in ('next.py','final.py')]


def segments(path):
    return [n for _,n in path], np.asarray([q for q,_ in path],'<f8').tobytes()


def box(side=1):
    return np.array([side*.08,-.17]),np.array([1.,0]),.23,.15,.10


class Consolidation(unittest.TestCase):
    def test_source(self):
        code = (root/'final.py').read_bytes()
        self.assertEqual(len(code),116292)
        self.assertEqual(sha256(code).hexdigest(),
                         '1303f5ac509d1eec4acc8ed42d516ece7187d2d3ff73de38239ba3bb1c63d112')

    def test_leg_roles(self):
        # One refinement now covers donor, direct, staged and both retry roles.
        count = 0
        roles = [(-1,False),(0,False),(0,True),(1,False),(1,True),(2,False),(3,True)]
        for side,dx,dy,w,z in product((-1,1),(.13,.24,.29),(0,-.09),(.024,.074),(.085,.122)):
            case = box(side)
            src = (side*(.08+dx),-.17+dy,.022,-np.pi/2,.89*w)
            dst = (*case[0],z,-np.pi/2)
            for kind,slow in roles:
                raw = old['nest_path'](side,src,dst,w,.14 if kind<0 else .248)
                if not raw:
                    continue
                count += 1
                path = deepcopy(raw)
                if kind < 0:
                    path = old['nest_clear'](path,side,src,case)
                    if .89*w > .060:
                        path = old['nest_pinch'](path,side,src,w,.19)
                    path = old['nest_relay'](side,path,case,.19,src,dst)
                else:
                    path = old['pack_path'](side,path,src,dst,w,.19,case,kind==1,
                        kind==3 or (not kind and slow),kind==1 and slow,kind>1)
                new['package_path'](raw,side,src,dst,w,.19,case,kind,slow)
                self.assertEqual(segments(path),segments(raw),(side,dx,dy,w,z,kind,slow))
        self.assertEqual(count,336)

    def test_ties_reach_and_fallback(self):
        src = (-.30,-.17,.022,0,.02)
        p,q = (-.04,-.12),(.04,-.12)
        for failures,target in [(set(),p),({p},q),({p,q},None)]:
            def solve(s,a,b,*args):
                if a[:2] not in failures:
                    return [s]
            with patch.dict(new,supports=lambda *_:[(.1,p,.02),(.1,q,.02)],nest_path=solve):
                result = list(new['nest_routes']([(src,.024,.19)],box()))
            self.assertEqual([r[-1] for r in result],[-1,1] if target else [0])
            if target:
                self.assertEqual(result[1][2][:2],target)

    def test_unreachable_detour(self):
        src = (.21,-.17,.022,-np.pi/2,.06)
        case = box()
        dst = (*case[0],.122,-np.pi/2)
        paths = []
        for g in (old,new):
            ik = g['ik']
            path = g['nest_path'](1,src,dst,.074,.248)
            heights = []
            def blocked(s,x,y,z,*args):
                heights.append(z)
                if z != case[-1]+.125:
                    return ik(s,x,y,z,*args)
            with patch.dict(g,ik=blocked):
                if g is old:
                    path = g['pack_path'](1,path,src,dst,.074,.19,case,False,False,False)
                else:
                    g['package_path'](path,1,src,dst,.074,.19,case,0,False)
            self.assertIn(.068,heights)
            self.assertIn(case[-1]+.125,heights)
            paths.append(segments(path))
        self.assertEqual(*paths)

    def test_series_and_duplicates(self):
        def check(points,n,roof=False):
            self.assertEqual(old['group'](points,n,roof),new['group'](points,n,roof))
        for size in (.03,.06):
            equal = [(i*size*2,0,size,101.) for i in (-1,0,1)]
            for points in permutations(equal+[(.001,0,size,97.)]):
                check(list(points),3)
                check(list(points),3,True)
            check(equal[:2],3)
            check(equal+[equal[1]],3)
        series = [(i*.1,0,i*.01,.9) for i in range(2,7)]
        check(series+[(.1,0,.145,2)],5)
        for points in permutations(series):
            check(list(points),5)

    def test_queue_boundaries(self):
        for g in (old,new):
            m = g['Motion']('transfer')
            self.assertEqual(m.take(),[])
            m.park()
            last = m.anchor
            spent = m.spent
            for failure in (None,(g['REST'][0],None),(None,g['REST'][1])):
                self.assertIsNone(m.take([(last[0],3,-1),(failure,3)]))
                self.assertIs(m.q,last)
            self.assertIsNone(m.take(end=g['CLEAR'],limit=spent))
            self.assertIs(last,m.anchor)
            self.assertEqual((m.spent,m.moves),(spent,[]))
        for side in (-1,1):
            queues = []
            for g in (old,new):
                m = g['Motion']('transfer')
                q = g['CLEAR'].copy()
                q[:,6] = [.14,.3]
                arm = q[(side+1)//2]
                moves = m.take([(arm,10,side),(q,12)],end=g['REST'])
                queues.append(np.asarray(moves,'<f8').tobytes())
            self.assertEqual(*queues)

    def test_plane(self):
        for x,y,h in product((-.23,0,.18),(-.29,-.1,.05),(0,.017,.084)):
            u,v = new['uv'](x,y,h)
            point = np.array(new['xy'](u,v))
            np.testing.assert_allclose(new['plane_xy'](point,h/.543),[x,y],rtol=0,atol=3e-16)


if __name__ == '__main__':
    unittest.main()
