"""Profile sharing in a single program using our fixed clean recordings.

Run without arguments to rebuild each compact source and check the portable
byte accounting. With --archive, also replay the fixed inputs on CPython 3.12.
Each nested function is charged to its enclosing operation. Entering a function
does not imply that every line ran. Executing a line from multiple instructions
does not establish a shared branch, or a gain from transfer.
"""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import cv2
import line_reuse as lines
import replay
import report
import sharing
import spelling
import tight
from replay import require

ROOT = Path(__file__).resolve().parents[1]
CORPUS = "75d4a12e1e66856f0b1def8deb2adeaec751378ac4d2a4c01eb39faa6cee24a3"
STAGES = {'u02': ('unified','tight'), 'u03': ('choices','tight'),
          'v02': ('shared','spelling'), 'w01': ('next','spelling'),
          'w03': ('final','expressions')}

# Exclude helpers by their function, not by the number of tasks reaching them.
# "Residual" remains an upper bound on the lines devoted to decisions.
UTILITY = {'dispatch_buffer','interpolate_park','kinematics','geometry',
           'image_utilities','object_readout'}
HELPERS = set("""
    plane_xy load_axes sites disk_gap pan_frame crust_mask opening_map components
    boxes strip_samples axial_grip cross_grip roll_path wrist_spin joint_path
    middle hand_rays change_window box_frame
    span_center projected camera_in_hand turn_to unit reach_at wrist ranked held
    wrists hands centered axial_box rotate_axes peg_distance contact_frame basis
    cycle travel_time Motion.__call__ overhead notches spin aligned grasp_cycle panels
""".split())


def excluded(functions):
    return {name for name in functions if name in HELPERS or lines.ROLE.get(name) in UTILITY}


def digest(blob):
    return sha256(blob).hexdigest()


def functions(source, expressions=()):
    # Method aliases injected by the general compactor are module overhead.
    # Only assignments replacing a named definition have an expression site.
    tree = ast.parse(source)
    if expressions:
        import expressions as syntax
        # This also rejects forged indices, escapes, and rewriting policy.
        syntax.undo(tree,expressions)
        lines = source.splitlines()
        for pos,_ in expressions:
            node = tree.body[pos]
            require(node.col_offset == 0 and node.lineno == node.end_lineno
                    and node.end_col_offset == len(lines[node.lineno-1]),
                    'expression shares a line')
    for node in tree.body:
        if isinstance(node,ast.FunctionDef):
            yield node.name,node
        if isinstance(node,ast.ClassDef):
            for child in node.body:
                if isinstance(child,ast.FunctionDef):
                    yield node.name+'.'+child.name,child


def sizes(raw,mini,meta):
    offsets = [0]
    for row in mini.splitlines(keepends=True):
        offsets.append(offsets[-1]+len(row))
    result = {}
    end = 0
    small = functions(mini,meta.get('expressions',()))
    for (key,original),(name,compact) in zip(functions(raw),small,strict=True):
        owner,*method = key.split('.')
        mapped = meta['module'].get(owner,owner)
        if method:
            mapped += '.'+meta['members'].get(method[0],method[0])
        start = offsets[compact.lineno-1]
        require(mapped == name and end <= start and key not in result,'ambiguous span')
        end = offsets[compact.end_lineno]
        result[key] = (original.lineno,end-start)
    return result


def build(tag):
    source,kind = STAGES[tag]
    raw = replay.regular(ROOT/'reference'/(source+'.py'))
    if kind in ('lexicon','expressions'):
        import lexicon
        passes = lexicon.EXPRESSIONS if kind == 'expressions' else lexicon.STRICT
        result,meta = lexicon.shorten(raw.decode(),passes)
        meta = dict(meta['base'],expressions=meta.get('expressions',[]))
    else:
        require(kind in ('tight','spelling'),'unknown builder')
        result,meta = (tight if kind=='tight' else spelling).shorten(raw.decode())
    return raw,result.encode(),meta


def costs(length,reach,nbytes):
    counter = Counter(module=nbytes-sum(v for _,v in length.values()))
    require(counter['module'] >= 0,'negative module size')
    for name,(_,width) in length.items():
        tasks = reach[name]
        bucket = 'shared' if len(tasks)>1 else tasks[0] if tasks else 'unseen'
        counter[bucket] += width
    return dict(counter)


def profile(raw,mini,meta,archive,proof):
    comparison = report.comparison(proof)
    require(comparison['total']==511 and comparison['corpus_sha256']==CORPUS
            and not comparison['different'] and comparison['policy_sha256']==[digest(raw),digest(mini)],
            'expected the named program pair and matching command streams')
    _,recordings = sharing.inventory(archive, ['gen12-obs-p1','g12c-relay-b','g12c-tools-d'],
                                    ['g12c-plunge-a'],CORPUS)
    program = compile(raw,'<policy>','exec')
    defs = list(sharing.definitions(raw,program))
    codes,index = lines.index(raw,program)
    entered,spans = defaultdict(set),defaultdict(set)
    stream = sha256()
    per_task = defaultdict(Counter)
    with sharing.monitor(defs) as seen,lines.monitor(codes) as hits:
        for (task,path,calls),rec in zip(recordings,proof['episodes'],strict=True):
            frames = [replay.frame(path,c) for c in calls]
            seen.clear()
            row = lines.run(program,frames,calls,hits)
            require(row==rec['a']==rec['b'] and task==rec['episode'].split('/')[1],
                    'instrumented replay changed')
            stream.update(bytes.fromhex(row['sha256']))
            per_task[task].update(episodes=1,calls=row['calls'],rows=row['rows'])
            for fn in seen:
                entered[fn].add(task)
            for line in hits:
                spans[line].add(task)
    require(comparison['command_sha256']==[stream.hexdigest()]*2,'stream mismatch')
    info = sharing.summarize(defs,entered,len(raw))
    reach = {item['name']: item['tasks'] for item in info['functions']}
    hits = lines.summarize(index,spans)
    return summarize(raw,mini,meta,reach,hits,stream.hexdigest(),dict(per_task))


def summarize(raw,mini,meta,reach,hits,stream,per_task):
    length = sizes(raw,mini,meta)
    omit = excluded(length)
    residual,decisions = Counter(),{}
    require(set(reach)==set(length),'function inventory changed')
    for name in length.keys()-omit:
        row = hits['functions'].get(name,{})
        residual.update({k:v for k,v in row.items() if k!='role'})
        if row.get('shared_lines'):
            decisions[name] = dict(compact=length[name][1], shared_lines=row['shared_lines'],
                                  shared_token_bytes=row['shared_token_bytes'], tasks=reach[name])
    return dict(raw_sha256=digest(raw),compact_sha256=digest(mini),readable=len(raw),compact=len(mini),
                command_sha256=stream,corpus_sha256=CORPUS,per_task=per_task,reach=reach,
                cost=costs(length,reach,len(mini)),excluded=sorted(omit),lines=hits['totals'],
                residual=dict(residual),decisions=decisions)


def verify(raw,mini,meta,record):
    length = sizes(raw,mini,meta)
    require(record['raw_sha256']==digest(raw) and record['readable']==len(raw)
            and record['compact_sha256']==digest(mini) and record['compact']==len(mini),'wrong bytes')
    require(record['corpus_sha256']==CORPUS and set(record['per_task'])==replay.CLEAN and
            sum(r['episodes'] for r in record['per_task'].values())==511,'recording set')
    report.digest(record['command_sha256'])
    reach = record['reach']
    require(set(reach)==set(length) and all(ts==sorted(set(ts)) and set(ts)<=replay.CLEAN
            for ts in reach.values()),'invalid reach')
    require(record['excluded']==sorted(excluded(length)) and
            record['cost']==costs(length,reach,len(mini)),'allocation changed')
    items = record['decisions']
    for name,row in items.items():
        require(name in reach and name not in record['excluded'] and len(reach[name])>=2
                and row['tasks']==reach[name] and row['compact']==length[name][1] and
                row['shared_lines']>0 and row['shared_token_bytes']>0,'unexplained residual')
    for key in ('shared_lines','shared_token_bytes'):
        require(sum(r[key] for r in items.values())==record['residual'][key]<=record['lines'][key],
                'inconsistent shared count')
    for counts in (record['residual'],record['lines']):
        for key in ('lines','token_bytes'):
            require(sum(counts.get(group+'_'+key,0) for group in ('unseen','single','shared'))
                    ==counts[key],'line accounting mismatch')
    return sum(len(ts)>1 for ts in reach.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--stage',choices=STAGES)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    data = replay.parse(replay.regular(ROOT/'docs/decisions.json'))
    require(set(data)==set(STAGES),'missing stage')
    for tag in [args.stage] if args.stage else STAGES:
        raw,mini,meta = build(tag)
        record = data[tag]
        shared = verify(raw,mini,meta,record)
        if args.archive:
            path = args.archive/'continuation'/'comparisons'/(tag+'.json')
            actual = profile(raw,mini,meta,args.archive,replay.parse(replay.regular(path)))
            require(record==actual,'replay differs')
        print(tag, 'shared functions',shared,'compact bytes',record['cost']['shared'],
              'shared lines',record['lines']['shared_lines'],
              'outside helpers',record['residual']['shared_lines'])


if __name__=='__main__':
    main()
