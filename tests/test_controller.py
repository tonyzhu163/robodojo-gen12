"""Replay fresh clean observations, checking simultaneous lanes and exact bytes."""
from pathlib import Path
from hashlib import sha256
import json,sys
import cv2
import numpy as np

def inspect(source,heads):
    code=compile(source.read_bytes(),'policy.py','exec')
    def new():
        ns={}
        exec(code,ns)
        return ns["policy"]
    shared=new()
    cases=[]
    for group in json.loads(heads.read_bytes()).values():
        for rel,text in group:
            path=heads.parent/rel
            root=path.parents[3]
            pin=json.loads((root/'perf_manifest.json').read_bytes())
            assert pin['seed']==0 and not pin['has_random_tasks']
            a=cv2.imread(str(path))[:,:,::-1].copy()
            record=next(r for r in map(json.loads,(path.parent/'records.jsonl').read_text().splitlines()) if r['rgb']==path.name)
            assert sha256(a.tobytes()).hexdigest()==record['image'] and text==record['instruction']
            a.flags.writeable=False
            cases.append([a,text,new(),None,None])
    assert cases
    rows=0
    for r in range(200):
        if not cases:break
        for case in cases[::-1 if r%2 else 1]:
            a,text,fn,x,y=case
            left,case[3]=shared(a,text,x)
            right,case[4]=fn(a,text,y)
            assert (case[3] is None)==(case[4] is None)
            if case[3] is None:
                assert left==right==[]
                continue
            q=np.asarray(left,dtype='<f8')
            assert q.ndim==2 and q.shape==(len(left),14) and len(q) and np.isfinite(q).all()
            assert ((q[:,6::7]>=0)&(q[:,6::7]<=1)).all()
            assert q.tobytes()==np.asarray(right,dtype='<f8').tobytes()
            rows+=len(q)
        cases=[c for c in cases if c[3] is not None]
    assert not cases and rows
    print('Synchronous vs isolated evaluation on the same still images:',rows,'command rows')

if __name__=='__main__':
    cv2.setNumThreads(1)
    inspect(Path('official/RGBCode/policy.py'),Path(sys.argv[1]))
