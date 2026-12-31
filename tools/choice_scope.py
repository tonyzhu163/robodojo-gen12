"""Which shared choices affect outgoing commands on fixed clean histories?

These diagnostics operate in memory on the pinned readable policy. Each
variant changes exactly one named decision. Compare up to the first change
of a command queue or end flag. No altered frames, rollout or success labels.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import struct

import cv2
import first_plan
import decisions
import replay
import sharing
from replay import require

ROOT = Path(__file__).resolve().parents[1]
RAW = '1303f5ac509d1eec4acc8ed42d516ece7187d2d3ff73de38239ba3bb1c63d112'
STREAM = '31604de62b1ccd4d082b4676002134e721ac56cbe2e41424d7c76aa2b4998874'
# The first variant checks the harness itself. It changes only parentheses.
CHANGES = {
    'control': ('Motion.take', 'if (a[:,:,6]<.4).any():', 'if ((a[:,:,6]<.4).any()):'),
    'first scale': ('group', 'for _,_,diameter,aspect in points:',
                    'for _,_,diameter,aspect in points[:1]:'),
    'ignore footprint': ('group', 'if gap_xy(a,p)>.45*(a[2]+p[2])]', 'if a!=p]'),
    'first support': ('supports', 'yield min(free,hand,y+.39-diameter/2),point,free',
                      'yield min(free,hand,y+.39-diameter/2),point,free\n        return'),
    'no pad guard': ('pick_path', 'if contact>=reach+.001:', 'if True:'),
    'no half-turn': ('pick_path', 'for d in (-pi,0.,pi)', 'for d in (0.,)'),
    'first arm': ('Motion.transfer', 'for _,s in hands(a,b):', 'for _,s in hands(a,b)[:1]:'),
    'no smoothing': ('Motion.take', 'if (a[:,:,6]<.4).any():', 'if False:'),
}
TYPES = ('equal','end','length','value')


def alternatives(raw):
    require(sha256(raw).hexdigest()==RAW,'source mismatch')
    text = raw.decode()
    for key,(_,before,after) in CHANGES.items():
        require(text.count(before)==1,'ambiguous edit')
        yield key, text.replace(before,after).encode()


def compare(code,frames,calls,reference):
    """Fresh namespace, same inputs. Don't consume an image past a divergence."""
    ctx = {'__name__':'candidate'}
    exec(code,ctx)
    memory = None
    for index,base in enumerate(reference):
        frame = frames[index].copy()
        frame.flags.writeable = False
        queue,memory = ctx['policy'](frame,calls[index]['instruction'],memory)
        actual = replay.commands(queue,memory)
        if actual != base:
            if not actual or not base:
                return 'end'
            return 'length' if len(actual)!=len(base) else 'value'
    require(len(reference)==len(calls) or not reference[-1],'short reference')
    return 'equal'


OPENING = '3e4ae539db183090938d356e567f5241f27d0e2918205e71a7def01ddb2f3127'
FIRST = 'cab66c64ee4487ecfa3cf9b020cf5c838bf760d404cbe67904fe36f817d2b556'


def openings(raw,archive):
    # Balance the recording frequencies. Only the fixed park and the first
    # outgoing queue are visible on each of the 20 distinct views per task.
    cv2.setNumThreads(1)
    programs = {key:compile(blob,'<opening test>','exec') for key,blob in alternatives(raw)}
    base = compile(raw,'<opening base>','exec')
    entries,corpus = first_plan.inventory(archive,OPENING)
    stream = sha256()
    counts = {name:{task:0 for task in replay.CLEAN} for name in CHANGES}
    for folder,record in entries:
        task = folder.parent.name
        frame = replay.frame(folder,record)
        plan = first_plan.run(base,frame,record['instruction'])
        for n,end,block in plan:
            stream.update(struct.pack('<Q?',n,end))
            stream.update(block)
        queues = [block for n,end,block in plan]
        for name,code in programs.items():
            counts[name][task] += compare(code,[frame]*2,[record]*2,queues)!='equal'
    return dict(corpus=corpus,stream=stream.hexdigest(),changed=counts)


def validate_opening(saved):
    require(saved['corpus']==OPENING and saved['stream']==FIRST,'different openings')
    count = saved['changed']
    require(count.keys()==CHANGES.keys(),'different opening tests')
    for name,rows in count.items():
        require(set(rows)==replay.CLEAN and all(type(n) is int and 0<=n<=20 for n in rows.values()),
                'invalid opening counts')
    require(not any(count['control'].values()),'opening control changed')


def measure(raw,archive):
    cv2.setNumThreads(1)
    variants = {key:compile(blob,'<test>','exec') for key,blob in alternatives(raw)}
    code = compile(raw,'<policy>','exec')
    definitions = list(sharing.definitions(raw,code))
    names = {id(fn):fn.co_qualname for fn,_ in definitions}
    _,recordings = sharing.inventory(archive,['gen12-obs-p1','g12c-relay-b','g12c-tools-d'],
                                     ['g12c-plunge-a'],decisions.CORPUS)
    stream = sha256()
    total = Counter()
    results = {key:{} for key in CHANGES}
    with sharing.monitor(definitions) as seen:
        for task,folder,calls in recordings:
            frames = [replay.frame(folder,row) for row in calls]
            seen.clear()
            queues,item = replay.run(code,frames,calls)
            entered = {names[i] for i in seen}
            stream.update(bytes.fromhex(item['sha256']))
            total[task] += 1
            for key,program in variants.items():
                if CHANGES[key][0] in entered:
                    kind = compare(program,frames,calls,queues)
                    row = results[key].setdefault(task,dict.fromkeys(TYPES,0))
                    row[kind] += 1
    return dict(source=RAW,corpus=decisions.CORPUS,stream=stream.hexdigest(),
                totals=dict(total),changes=results,opening=openings(raw,archive),
                tests={k:sha256(v).hexdigest() for k,v in alternatives(raw)})


def validate(raw,profile,result):
    require(result['source']==profile['raw_sha256']==RAW
            and result['corpus']==profile['corpus_sha256']==decisions.CORPUS
            and result['stream']==profile['command_sha256']==STREAM,'different inputs or commands')
    validate_opening(result['opening'])
    totals = result['totals']
    require(totals=={k:r['episodes'] for k,r in profile['per_task'].items()}
            and set(totals)==replay.CLEAN and all(type(n) is int and n>0 for n in totals.values())
            and sum(totals.values())==511,'recording count')
    require(result['tests']=={k:sha256(v).hexdigest() for k,v in alternatives(raw)}
            and result['changes'].keys()==CHANGES.keys(),'changed interventions')
    entered = {}
    for key,rows in result['changes'].items():
        name = CHANGES[key][0]
        require(sorted(rows)==profile['reach'][name],'different scope')
        for task,counts in rows.items():
            require(set(counts)==set(TYPES) and all(type(v) is int and v>=0 for v in counts.values()),
                    'invalid counts')
            n = sum(counts.values())
            require(0<n<=totals[task] and n==entered.setdefault((task,name),n),'inconsistent entries')
            if key=='control':
                require(n==counts['equal']==totals[task],'no-op changed output')
    require(set(result['changes']['control'])==set(totals),'incomplete control')


def table(result):
    lines = ['| Test | Tasks with changes | Changed histories | Entered histories | Changed openings / 240 |',
             '|---|---:|---:|---:|---:|']
    for name in CHANGES:
        rows = result['changes'][name]
        n = [sum(d.values()) for d in rows.values()]
        changed = [k-d['equal'] for k,d in zip(n,rows.values(),strict=True)]
        views = sum(result['opening']['changed'][name].values())
        lines.append(f"| {name} | {sum(x>0 for x in changed)}/{len(n)} | {sum(changed)} | {sum(n)} | {views} |")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,help='rerun on the private clean recordings')
    parser.add_argument('--export',action='store_true',help='save the verified counts')
    args = parser.parse_args()
    if args.export and not args.archive:
        parser.error('--export needs --archive')
    raw = replay.regular(ROOT/'reference/final.py')
    profile = replay.parse(replay.regular(ROOT/'docs/decisions.json'))['w03']
    path = ROOT/'docs/choice-scope.json'
    if args.archive:
        actual = measure(raw,args.archive)
        validate(raw,profile,actual)
        if args.export:
            path.write_text(json.dumps(actual,sort_keys=True,indent=2)+'\n')
    saved = replay.parse(replay.regular(path))
    validate(raw,profile,saved)
    if args.archive:
        require(saved==actual,'replay differs')
    print(table(saved))


if __name__=='__main__':
    main()
