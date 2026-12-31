"""Compare executable UTF-8 bytes, holding a compactor fixed across sources.

All columns are CPU builds. Only the rows joined to simulation receipts
by exact digest have live measurements. Run --rebuild to check every cell.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import lexicon
import replay
import report
import spelling
import study
import tight
from replay import require

ROOT = Path(__file__).resolve().parents[1]
# Readable lineage only. A behavior edit can also make the program shorter.
LINEAGE = [
    ('expanded','Full 05','start'),
    ('consolidated','Full 07','algorithmic'),
    ('unified','U01','algorithmic'),
    ('choices','U03','behavior'),
    ('shared','V01','algorithmic'),
    ('smoothed','H07','behavior'),
    ('next','W01','behavior'),
    ('final','W02','algorithmic'),
]
COMPACT = [('consolidated','tight','Full 08'),('unified','tight','U02'),
           ('shared','spelling','V02'),('final','lexicon','W03')]
MODES = ('raw','tight','spelling','lexicon')


def stamp(blob):
    return dict(bytes=len(blob),sha256=sha256(blob).hexdigest())


def builds(raw):
    source = raw.decode()
    for name,builder in [('tight',tight.shorten),('spelling',spelling.shorten),
                         ('lexicon',lambda s:lexicon.shorten(s,lexicon.EXPRESSIONS))]:
        text,_ = builder(source)
        yield name,stamp(text.encode())


def check(table,reference,*,rebuild=False):
    require(set(table)=={k for k,_,_ in LINEAGE},'source list')
    seen = {}
    for source,_,_ in LINEAGE:
        row = table[source]
        require(set(row)==set(MODES),'missing build')
        for entry in row.values():
            require(set(entry)=={'bytes','sha256'} and report.count(entry['bytes'])>0,'build fields')
            h = report.digest(entry['sha256'])
            require(seen.setdefault(h,entry['bytes'])==entry['bytes'],'length drift')
        raw = replay.regular(reference/(source+'.py'))
        require(row['raw']==stamp(raw),'readable source mismatch')
        if rebuild:
            require(row==dict(raw=stamp(raw),**dict(builds(raw))),'rebuild differs for '+source)


def join(table,panels):
    by_id = {p['trial']:p for p in panels}
    expected = [(name,'raw',trial) for name,trial,_ in LINEAGE]+COMPACT
    for name,mode,trial in expected:
        p = by_id[trial]
        require(table[name][mode]==dict(bytes=p['policy_bytes'],sha256=p['policy_sha256']),
                'different tested program for '+trial)
    for name,trial,change in LINEAGE[1:]:
        require(by_id[trial]['phase']==('expand' if change=='behavior' else change),'wrong change type')


def savings(table,mode):
    """Start from the initial delivery and end at the new compact delivery.

    Apply the chosen compactor to BOTH ends of every readable transition.
    Charge both boundary changes in compactor to the formatting bucket.
    """
    require(mode in MODES[1:],'choose a compactor')
    def size(source,style=mode):
        return table[source][style]['bytes']
    first,last = size('consolidated','tight'),size('final','lexicon')
    total = Counter(formatting=first-size('consolidated')+size('final')-last)
    prior = 'consolidated'
    for current,_,phase in LINEAGE[2:]:
        total[phase] += size(prior)-size(current)
        prior = current
    require(sum(total.values())==first-last,'inconsistent decomposition')
    return dict(total)


def render(table):
    lines = ['| Source | Readable | Tight | Spelling | Lexicon ESPRL |','|---|---:|---:|---:|---:|']
    for name,_,_ in LINEAGE:
        row = ' | '.join(f"{table[name][mode]['bytes']:,}" for mode in MODES)
        lines.append(f"| {name} | {row} |")
    lines.extend(['','| Fixed compactor | Formatting | Consolidation | Behavior edits |',
                  '|---|---:|---:|---:|'])
    for mode in MODES[1:]:
        d = savings(table,mode)
        lines.append(f"| {mode} | {d['formatting']:,} | {d['algorithmic']:,} | {d['behavior']:,} |")
    return '\n'.join(lines)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild',action='store_true',help='verify all 24 compact outputs')
    parser.add_argument('--study',type=Path,help='join to the full clean practice study')
    args = parser.parse_args()
    table = replay.parse(replay.regular(ROOT/'docs/bytes.json'))
    check(table,ROOT/'reference',rebuild=args.rebuild)
    if args.study:
        join(table,study.verify(replay.parse(replay.regular(args.study))))
    print(render(table))
