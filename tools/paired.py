"""Pair two policies on the same scheduled clean practice layouts.

Example
    uv run --frozen python -B tools/paired.py "Full 08" "Full 09"

Use --pool for all full checks of the two sources. A repeated check is
another outcome on a layout, never a new layout. Report the empirical
2.5% and 97.5% quantiles of the paired change after resampling layouts
within each task. These describe sensitivity to the practiced examples.
They do not estimate performance on new scenes or account for selection.
"""
import argparse
from collections import Counter
from math import lcm
from pathlib import Path
import re

import study
from trials import read, require


def quantiles(differences):
    """Discrete empirical bootstrap. Keep counts exact, including ties."""
    mass = Counter({0:1})
    for values in differences:
        require(len(values)>0, 'empty task')
        weights = Counter(values)
        for _ in values:
            result = Counter()
            for total,ways in mass.items():
                for delta,n in weights.items():
                    result[total+delta] += ways*n
            mass = result
    denominator = sum(mass.values())
    def at(p):
        cumulative = 0
        for value,count in sorted(mass.items()):
            cumulative += count
            if 40*cumulative >= p*denominator:
                return value
    return at(1),at(39)


def pair(left,right):
    """Return changes in units of one average win over the two repeat groups."""
    require(left and right,'missing group')
    a,b = len(left),len(right)
    unit = lcm(a,b)
    rows = left+right
    require(len({r['trial'] for r in rows}) == len(rows),'repeated trial')
    for group in (left,right):
        require(len({r['policy_sha256'] for r in group})==1,'mixed sources')
    for r in rows:
        require(r['layout_sha256']==rows[0]['layout_sha256']
                and sorted(r['layout_sha256'])==sorted(r['bits'])==study.TASK_NAMES,
                'different layout signatures')
        require(all(re.fullmatch('[01-]{20}',v) for v in r['bits'].values()),'invalid slots')
    differences = []
    counts = []
    for task in study.TASK_NAMES:
        diff = []
        for slots in zip(*(r['bits'][task] for r in rows),strict=True):
            # A missing result scores zero. Keep it in the denominator.
            diff.append(slots[a:].count('1')*(unit//b) - slots[:a].count('1')*(unit//a))
        differences.append(diff)
        before,after,missing = ([sum(r['bits'][task].count('1') for r in g)
                                 for g in (left,right)]+[sum(r['bits'][task].count('-') for r in rows)])
        up,down = sum(x>0 for x in diff),sum(x<0 for x in diff)
        counts.append([before,after,up,down,missing])
    totals = list(map(sum,zip(*counts,strict=True)))
    lo,hi = quantiles(differences)
    return counts,totals,tuple(v/unit for v in (sum(map(sum,differences)),lo,hi))


def select(panels,name,pool):
    selected = [p for p in panels if p['trial']==name]
    require(len(selected)==1,'need exactly one full check named '+name)
    if pool:
        return [p for p in panels if p['policy_sha256']==selected[0]['policy_sha256']]
    return selected


def describe(left,right):
    counts,totals,(delta,lo,hi) = pair(left,right)
    labels = [' + '.join(r['trial'] for r in g) for g in (left,right)]
    trials = (len(left),len(right))
    row = lambda items: '| '+' | '.join(map(str,items))+' |'
    return '\n'.join([
        row(['Task',*labels,'Up','Down','Missing slots']),
        row(['---']+['---:']*5),
        *(row([f'`{name}`',*values]) for name,values in zip(study.TASK_NAMES,counts,strict=True)),
        row(['**Total**',*totals]),'',
        f'Each task has {20*trials[0]} and {20*trials[1]} scheduled outcomes on 20 layouts. '
        'Up and down count layouts by the sign of their change in average success. '
        'Both groups count missing slots as losses.','',
        f'Average change {delta:+.2f} wins per 240. The central 95% of paired resamples '
        f'runs from {lo:+.2f} to {hi:+.2f} wins. This only describes sensitivity to '
        'the composition of the development panel.'])


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('before')
    parser.add_argument('after')
    parser.add_argument('--pool',action='store_true',help='include all exact-source repeats on each side')
    parser.add_argument('--study',type=Path,default=study.ROOT/'docs/study.json')
    args = parser.parse_args()
    panels = study.verify(read(args.study))
    print(describe(*(select(panels,name,args.pool) for name in (args.before,args.after))))
