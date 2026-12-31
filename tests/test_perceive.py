"""Replay fresh, arm-clear images and check all five transfers are reachable."""
import json
import sys
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reference.consolidated import Motion, dolls, doll_row, cost


def check(index):
    count,high=0,0
    for path, text in json.loads(index.read_bytes())['sort_nesting_dolls_by_size']:
        assert 'dolls' in text.lower()
        im=cv2.imread(str(index.parent/path))[:,:,::-1].copy()
        im.flags.writeable=False
        pieces=sorted(dolls(im))
        assert len(pieces)==5 and pieces==sorted(dolls(im))
        goals,stage=doll_row(pieces)
        assert len(set(v for u,v in goals))==1 and goals==sorted(goals)
        m=Motion()
        n=len(m.park())
        for (d,x,y,z,a,w),(u,v) in zip(pieces,goals,strict=True):
            start=x,y,z,a
            stops=[(u,v,z+.008,a)]
            if x*u<0 and min(max(cost(s,start),cost(s,(u,v))) for s in (-1,1))>.495:
                stops.insert(0,(*stage,z+.005,a))
            for b in stops:
                assert m.transfer(start,b,w,.152 if z<.84*d and d>.054 else .102,pace=1.37 if d>.078 else 1,
                                  margin=.45 if z<.84*d and d>.054 else .24)
                path=m.park()
                assert np.asarray(path).shape==(len(path),14) and np.isfinite(path).all()
                n+=len(path)
                start=(*b[:2],z,a)
        n+=len(m.park(True))
        assert n<1050
        count+=1
        high=max(high,n)
    print(count,'five-piece plans, nominal maximum',high)


if __name__=='__main__':
    cv2.setNumThreads(1)
    for arg in sys.argv[1:]:
        check(Path(arg))
