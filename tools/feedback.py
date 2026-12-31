"""Measure a conservative lower bound on same-call camera use in fixed RGB histories.

The probe tracks selected OpenCV inputs and NumPy array methods in CPython 3.12.
Bare indexing, later uses, copies and transformed arrays can escape detection.
No image, command or task setting is changed. A read need not affect a decision.
"""
import argparse
import builtins
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from types import BuiltinMethodType, CodeType

import cv2
import numpy as np

import lexicon
import replay
import report
import sharing
from replay import require

ROOT = Path(__file__).resolve().parents[1]
CORPUS = '75d4a12e1e66856f0b1def8deb2adeaec751378ac4d2a4c01eb39faa6cee24a3'
# Inspect only inputs. Destination arrays and warp matrices must not count.
SOURCES = {k:('src',) for k in
           ('cvtColor','split','GaussianBlur','warpPerspective','warpAffine','remap','Sobel','boxFilter')}
SOURCES.update(Canny=('image',),absdiff=('src1','src2'),subtract=('src1','src2'))


DEPLOYED = 'c31c613c5092d263909498bce5927557532acf67040265dfc12d2401ec5b740a'
COMMANDS = '31604de62b1ccd4d082b4676002134e721ac56cbe2e41424d7c76aa2b4998874'


class Camera:
    def __init__(self):
        self.begin(None)

    def begin(self,image):
        self.image = image
        self.reads = set()

    def __getattr__(self,name):
        op = getattr(cv2,name)
        if name not in SOURCES:
            return op
        def observed(*args,**kw):
            result = op(*args,**kw)
            if self.image is not None and name not in self.reads:
                for pos,label in enumerate(SOURCES[name]):
                    arg = args[pos] if pos<len(args) else kw.get(label)
                    if isinstance(arg,np.ndarray) and np.shares_memory(self.image,arg):
                        self.reads.add(name)
                        break
            return result
        return observed

    def load(self,code):
        # Intercept the import before the compact source binds function aliases.
        # Never replace the process-wide module or any of its attributes.
        def local_import(name,*args,**kwargs):
            if name=='cv2':
                return self
            return builtins.__import__(name,*args,**kwargs)
        ns = {'__name__':'candidate','__builtins__':dict(vars(builtins),__import__=local_import)}
        exec(code,ns)
        return ns['policy']


@contextmanager
def array_methods(programs,cameras):
    """Observe actual ndarray method descriptors in policy code only."""
    api = sys.monitoring
    slot = next(i for i in range(6) if api.get_tool(i) is None)
    event = api.events.CALL
    names = 'min max mean std sum ptp all any astype copy tolist'
    methods = {id(getattr(np.ndarray,key)):key for key in names.split()}
    def nested(code):
        yield code
        for value in code.co_consts:
            if isinstance(value,CodeType):
                yield from nested(value)
    codes = {id(c):(c,camera) for p,camera in zip(programs,cameras,strict=True) for c in nested(p)}

    def observe(code,offset,fn,arg):
        # The compact variadic wrappers emit CALL_FUNCTION_EX with a bound
        # method. In a direct call the descriptor and self arrive separately.
        if isinstance(fn,BuiltinMethodType) and isinstance(fn.__self__,np.ndarray):
            arg = fn.__self__
            fn = getattr(type(arg),fn.__name__,None)
        key = methods.get(id(fn))
        if key and isinstance(arg,np.ndarray):
            camera = codes[id(code)][1]
            if camera.image is not None and np.shares_memory(arg,camera.image):
                camera.reads.add('ndarray.'+key)

    api.use_tool_id(slot,'camera')
    try:
        api.register_callback(slot,event,observe)
        for code,_ in codes.values():
            api.set_local_events(slot,code,event)
        yield
    finally:
        for code,_ in codes.values():
            api.set_local_events(slot,code,0)
        api.register_callback(slot,event,None)
        api.free_tool_id(slot)


def episode(programs,cameras,path,calls):
    for camera in cameras:
        camera.begin(None)
    policies = [camera.load(code) for camera,code in zip(cameras,programs,strict=True)]
    states = [None,None]
    digest = sha256()
    rows = 0
    events = []
    for record in calls:
        image = replay.frame(path,record)
        image.flags.writeable = False
        outputs = []
        for i,(camera,policy) in enumerate(zip(cameras,policies,strict=True)):
            camera.begin(image)
            actions,states[i] = policy(image,record['instruction'],states[i])
            require(sha256(image).hexdigest()==record['image'],'modified image')
            block = replay.commands(actions,states[i])
            outputs.append(struct.pack('<Q?',len(actions),not block)+block)
        require(outputs[0]==outputs[1],'commands differ')
        require(cameras[0].reads==cameras[1].reads,'direct input calls differ')
        digest.update(outputs[0])
        rows += len(actions)
        events.append(sorted(cameras[0].reads))
        if not block:
            break
    return digest.digest(),events,rows


def counts(events,rows):
    later = sum(map(bool,events[2:]))
    opencv = sum(any(k in SOURCES for k in e) for e in events[2:])
    return dict(histories=1,calls=len(events),rows=rows,first=int(bool(events[0])),
                second=int(len(events)>1),initial=int(len(events)>1 and bool(events[1])),
                eligible=int(len(events)>2),later_calls=max(0,len(events)-2),
                later_reads=later,with_later=int(later>0),
                opencv=opencv,with_opencv=int(opencv>0))


def totals(records):
    total = Counter()
    for row in records.values():
        total.update(row)
    return dict(total)


def verify(data,source):
    require(set(data)=={'source','policy','corpus','stream','per_task'}
            and data['source']==sha256(source).hexdigest() and data['policy']==DEPLOYED
            and data['corpus']==CORPUS and data['stream']==COMMANDS, 'different inputs or output')
    records = data['per_task']
    require(records.keys()==replay.CLEAN,'wrong task inventory')
    for row in records.values():
        require(row.keys()==counts([[]],0).keys() and
                all(type(v) is int and v>=0 for v in row.values()), 'bad counts')
        require(row['first']==0 and 0<row['histories']<=row['calls']
                and row['eligible']<=row['second']<=row['histories']
                and row['initial']<=row['second']
                and row['later_calls']==row['calls']-row['histories']-row['second']
                and row['eligible']<=row['later_calls']
                and row['with_later']<=row['eligible']
                and row['with_later']<=row['later_reads']<=row['later_calls']
                and bool(row['with_later'])==bool(row['later_reads'])
                and bool(row['with_opencv'])==bool(row['opencv'])
                and row['with_opencv']<=row['opencv']<=row['later_reads']
                and row['with_opencv']<=row['with_later']
                and row['with_later']-row['with_opencv']<=row['later_reads']-row['opencv'],
                'impossible read counts')
    t = totals(records)
    require((t['histories'],t['calls'],t['rows'])==(511,17269,311206), 'wrong core stream')
    return t


def measure(archive,source):
    cv2.setNumThreads(1)
    compact = lexicon.shorten(source.decode(),lexicon.EXPRESSIONS)[0].encode()
    require(sha256(compact).hexdigest()==DEPLOYED, 'wrong compact build')
    proof = replay.parse(replay.regular(archive/'continuation/comparisons/w03.json'))
    pair = report.comparison(proof)
    require(pair['policy_sha256']==[sha256(source).hexdigest(),DEPLOYED]
            and pair['corpus_sha256']==CORPUS and pair['command_sha256']==[COMMANDS,COMMANDS]
            and not pair['different'],'unverified source pair')
    _,items = sharing.inventory(archive,['gen12-obs-p1','g12c-relay-b','g12c-tools-d'],
                                ['g12c-plunge-a'],CORPUS)
    code = [compile(s,'<policy>','exec') for s in (source,compact)]
    results = defaultdict(Counter)
    stream = sha256()
    cameras = [Camera(),Camera()]
    with array_methods(code,cameras):
        for (task,path,calls),rec in zip(items,proof['episodes'],strict=True):
            block,events,rows = episode(code,cameras,path,calls)
            require(task==rec['episode'].split('/')[1] and rec['a']['sha256']==block.hex()
                    and rec['a']['calls']==len(events) and rec['a']['rows']==rows,'changed replay')
            stream.update(block)
            results[task].update(counts(events,rows))
    return dict(source=sha256(source).hexdigest(),policy=DEPLOYED,corpus=CORPUS,
                stream=stream.hexdigest(),per_task=dict(results))


def table(rows):
    grid = ['| Task | Histories | Third call reached | Later OpenCV | Either method | Later calls | Calls with reads |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for name,r in [(f'`{k}`',v) for k,v in sorted(rows.items())]+[('**Total**',totals(rows))]:
        grid.append(f"| {name} | {r['histories']} | {r['eligible']} | {r['with_opencv']} | {r['with_later']} | "
                    f"{r['later_calls']} | {r['later_reads']} |")
    return '\n'.join(grid)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--export',action='store_true')
    args = parser.parse_args()
    if args.export and not args.archive:
        parser.error('--export requires --archive')
    file = ROOT/'docs/feedback.json'
    source = replay.regular(ROOT/'reference/final.py')
    if args.archive:
        measured = measure(args.archive,source)
        verify(measured,source)
        if args.export:
            file.write_text(json.dumps(measured,sort_keys=True,indent=2)+'\n')
    saved = replay.parse(replay.regular(file))
    verify(saved,source)
    if args.archive:
        require(saved==measured,'camera evidence differs')
    print(table(saved['per_task']))
