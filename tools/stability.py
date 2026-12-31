"""Count repeat outcomes on the same 240 scheduled development layouts.

Use the final expansion, identical repeats and its replay-checked compressions.
No repeated layout becomes a new observation of generalization. A slot with
a missing result is marked unknown here and remains a failure in the score.
"""
import argparse
import json
from pathlib import Path
import re

import progress
from trials import TASKS, require


def series(panels, checks):
    starts = [i for i, p in enumerate(panels) if p['phase'] == 'expand']
    require(starts and len(panels)-starts[-1] >= 2, 'need a paired development series')
    group = panels[starts[-1]:]
    identity = None
    for a, b in zip(group, group[1:]):
        if b['phase'] == 'repeat':
            require((b['digest'], b['size']) == (a['digest'], a['size']), 'changed repeat')
            continue
        require(b['phase'] in ('algorithmic', 'formatting') and b['size'] < a['size'],
                'expected a smaller source')
        matches = [r for r in checks if r['policy_sha256'] == [a['digest'], b['digest']]]
        require(len(matches) == 1, 'missing or ambiguous replay')
        r = matches[0]
        rows = r['rows']
        streams = r['command_sha256']
        require(len(streams) == len(rows) == 2 and streams[0] == streams[1]
                and rows[0] == rows[1] > 0 and r['compared_calls'] > 0
                and re.fullmatch('[0-9a-f]{64}', streams[0])
                and re.fullmatch('[0-9a-f]{64}', r['corpus_sha256'])
                and r['different'] == 0 and set(r['per_task']) == set(TASKS.values())
                and all(t['different'] == 0 and t['total'] > 0 for t in r['per_task'].values()),
                'no exact command agreement')
        signature = r['corpus_sha256'], streams[0], rows[0], r['compared_calls']
        require(identity is None or signature == identity, 'replay corpus or command stream changed')
        identity = signature
    return group


def outcomes(group):
    for i, name in enumerate(TASKS.values()):
        slots = [p['bits'][i] for p in group]
        require(all(re.fullmatch('[01-]{20}', s) for s in slots), 'invalid development slots')
        counts = [0]*4
        for results in zip(*slots, strict=True):
            state = set(results)
            index = 3 if '-' in state else 0 if state == {'1'} else 1 if '1' in state else 2
            counts[index] += 1
        yield name, [s.count('1') for s in slots] + counts


def table(group):
    labels = ['Task', *(p['label'] for p in group), 'Always passed', 'Mixed', 'Always missed', 'Incomplete']
    rows = list(outcomes(group))
    total = list(map(sum, zip(*(values for _, values in rows), strict=True)))
    def line(values):
        return '| ' + ' | '.join(map(str, values)) + ' |'
    return '\n'.join([line(labels), line(['---'] + ['---:']*(len(labels)-1)),
                       *(line([f'`{name}`', *values]) for name, values in rows),
                       line(['**Total**', *total])])


if __name__ == '__main__':
    import report
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('docs', nargs='?', type=Path, default=Path('docs'))
    docs = parser.parse_args().docs
    with (docs/'evidence.jsonl').open() as f:
        panels = progress.panels(report.records(map(json.loads, f)))
    checks = json.loads((docs/'parity.json').read_bytes())
    print(table(series(panels, checks)))
