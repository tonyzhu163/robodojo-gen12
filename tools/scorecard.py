"""Rebuild the development scorecard from the two portable ledgers.

Run without arguments to compare against docs/scorecard.md. Public
accounting checks cannot attest to the contents of private recordings.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import byte_table
import incidents
import paired
import study
from trials import read,require

ROOT = Path(__file__).resolve().parents[1]
CONTROLS = ('U03','V01','V02')
WATCH = ('arrange_largest_number','fold_clothes','pour_liquid_into_cup',
         'push_T','sort_nesting_dolls_by_size','stack_blocks','stack_bowls')
CONTACT = ('pack_objects_into_box','sweep_blocks','hang_mugs')
LAST = ('W01','W02','W03','W03R')


def panel_checks(panels,freeze):
    table = {p['trial']:p for p in panels}
    require(len(table)==len(panels),'duplicate trial')
    require(all(k in table for k in LAST+CONTROLS),'missing controls')
    digest = sha256(freeze).hexdigest()
    pin = json.loads(freeze)
    chosen = pin['files']['policy.py']
    require([p['trial'] for p in panels if p['policy_sha256']==chosen]==['W03','W03R'],
            'unexpected delivery')
    for key,phase,parent in zip(LAST,('expand','algorithmic','formatting','repeat'),
                                ('H07','W01','W02','W03'),strict=True):
        p = table[key]
        require((p['phase'],p['parent'])==(phase,parent),'wrong parent or phase')
        require(p['scheduled']==240 and p['seed']==0 and p['eval_num']==20
                and p['num_envs']==10 and p['trace'] is False,'not a clean panel')
        if key in LAST[2:]:
            require(p['policy_bytes']==pin['policy_bytes'] and all(
                j['freeze_sha256']==digest for j in p['jobs'].values()),'wrong deployment')
    require(table['W03']['commit_sha']==table['W03R']['commit_sha'],'changed source commit')
    return table


def confirm_transport(by,freeze):
    """Vary only policy.py, its size and derived checkpoint in the final manifest."""
    for name in LAST:
        panel = by[name]
        candidate = json.loads(freeze)
        digest = panel['policy_sha256']
        candidate['files']['policy.py'] = digest
        candidate['checkpoint'] = 'rgb-'+digest[:16]
        candidate['policy_bytes'] = panel['policy_bytes']
        stamp = sha256((json.dumps(candidate,sort_keys=True,indent=2)+'\n').encode()).hexdigest()
        require(panel['jobs'] and all(j['freeze_sha256']==stamp for j in panel['jobs'].values()),
                'changed package beyond the controller')


def guard(p,table):
    total = sum(p['per_task'][k] for k in WATCH)
    low = [k for k,n in p['per_task'].items()
           if n+4<=min(table[c]['per_task'][k] for c in CONTROLS)]
    return total,low


def table(header,rows):
    def row(cells):
        require(len(cells)==len(header),'ragged table')
        return '| '+' | '.join(str(x) for x in cells)+' |'
    return '\n'.join([row(header),row(['---']+['---:']*(len(header)-1)),
                      *[row(cells) for cells in rows]])


def frontier(points):
    return table(['Program','Bytes','Wins','Slots','Missing','Rate'],
                 [[' + '.join(p['names']),f"{p['size']:,}",p['wins'],240*p['n'],p['missing'],
                   f"{p['wins']/(240*p['n']):.2%}"] for p in points])


def task_grid(by):
    columns = ('Full 08','Full 09','H07','H07R')+LAST
    rows = []
    for name in study.TASK_NAMES:
        wins = [by[k]['per_task'][name] for k in columns]
        a,b = [by[k]['bits'][name] for k in ('W03','W03R')]
        both = sum(u==v=='1' for u,v in zip(a,b,strict=True))
        flips = sum(set(pair)=={'0','1'} for pair in zip(a,b,strict=True))
        absent = sum('-' in pair for pair in zip(a,b,strict=True))
        rows.append(['`'+name+'`',*wins,both,flips,absent])
    totals = ['**Total**',*map(sum,zip(*(row[1:] for row in rows),strict=True))]
    return table(['Task',*columns,'Both','Split','Gap'],[*rows,totals])


def comparisons(by):
    rows = []
    for a,b in [('Full 08','Full 09'),('V01','H07'),('H07','H07R'),('H07','W01'),
                ('W01','W02'),('W02','W03'),('W03','W03R'),('Full 08','W03')]:
        left,right = [by[a]],[by[b]]
        _,(_,_,up,down,missing),(change,lo,hi) = paired.pair(left,right)
        rows.append([a+' → '+b,up,down,missing,f'{change:+.0f}',f'{lo:+.0f} to {hi:+.0f}'])
    left,right = [by[k] for k in ('Full 08','Full 09')],[by[k] for k in ('W03','W03R')]
    _,(_,_,up,down,missing),(change,lo,hi) = paired.pair(left,right)
    rows.append(['Both old → both new',up,down,missing,f'{change:+.1f}',f'{lo:+.1f} to {hi:+.1f}'])
    return table(['Paired comparison','Up','Down','Missing slots','Change','Central 95%'],rows)


def replay_coverage(check):
    groups = [check[k] for k in ('core','supplement')]
    for g in groups:
        require(0 <= g['total'] <= g['compared_calls'] <= g['frames']
                and g['different']==0, 'inconsistent matched call count')
    captured = sum(g['frames'] for g in groups)
    used = sum(g['compared_calls'] for g in groups)
    return (f"Each comparison matched commands and termination markers on {used:,} calls "
            f"out of {captured:,} recorded frames. The programs ended before they could "
            f"consume the remaining {captured-used:,} frames.")


def replay_table(checks):
    a,b = [checks[k] for k in ('W02','W03')]
    for key in ('core','supplement','opening'):
        left,right = [{k:v for k,v in check[key].items() if k!='policy_sha256'}
                      for check in (a,b)]
        require(left==right, 'coverage changed across compression')
    counts = []
    for key in ('core','supplement'):
        piece = b[key]
        for field in ('total','complete'):
            require(sum(row[field] for row in piece['per_task'].values())==piece[field],
                    'replay task totals disagree')
    for task in study.TASK_NAMES:
        groups = [b[k]['per_task'].get(task,{'complete':0,'total':0}) for k in ('core','supplement')]
        require(all(0<=r['complete']<=r['total'] for r in groups),'bad end count')
        counts.append(['`'+task+'`',*[r['total'] for r in groups],
                       sum(r['complete'] for r in groups),sum(r['total']-r['complete'] for r in groups)])
    totals = list(map(sum,zip(*(row[1:] for row in counts),strict=True)))
    return table(['Task','Core','Supplement','Same endpoint','Other prefixes'],
                 [*counts,['**Total**',*totals]])


def pilot_groups(rows,by):
    """Describe positions in the ordered clean panel. Do not reweight the score."""
    small = [r for r in rows if r['eval_num']<20]
    require(all(r['eval_num'] in (2,3,10) for r in small),'new pilot length')
    out = []
    for start,end in ((0,3),(3,10),(10,20)):
        results = [v[start:end] for r in small for v in r['bits'].values()]
        matched = sum(len(s)-s.count('-') for s in results)
        cells = [f'{start+1}–{end}',12*(end-start),sum(map(len,results)),matched]
        for trials in (('Full 08','Full 09'),('W03','W03R')):
            values = [v[start:end] for k in trials for v in by[k]['bits'].values()]
            wins,slots = sum(v.count('1') for v in values),sum(map(len,values))
            require(slots==2*cells[1],'unbalanced positions')
            cells.append(f'{wins}/{slots} ({wins/slots:.2%})')
        out.append(cells)
    require(sum(r[2] for r in out)==sum(r['scheduled'] for r in small)
            and sum(r[3] for r in out)==sum(r['reported'] for r in small),'wrong pilot totals')
    return table(['Positions','Layouts','Short slots','Short returns','Earlier compact','Current compact'],out)


def repeat_transitions(by):
    """Two binary outcomes on a layout at each of two freezes."""
    old,new = ('Full 08','Full 09'), ('W03','W03R')
    grid = [[0]*3 for _ in range(3)]
    for name in study.TASK_NAMES:
        for a,b,c,d in zip(*(by[k]['bits'][name] for k in old+new),strict=True):
            require({a,b,c,d}<=set('01-'),'unknown slot')
            grid[(a,b).count('1')][(c,d).count('1')] += 1
    totals = list(map(sum,zip(*grid,strict=True)))
    require(sum(totals)==240 and
            sum(i*sum(row) for i,row in enumerate(grid))==sum(by[k]['successes'] for k in old)
            and sum(i*n for i,n in enumerate(totals))==sum(by[k]['successes'] for k in new),
            'repeat grid disagrees with panel scores')
    rows = [[f'{i} / 2',*row,sum(row)] for i,row in enumerate(grid)]
    rows.append(['**Layouts**',*totals,240])
    return table(['Earlier wins','Current 0 / 2','Current 1 / 2','Current 2 / 2','Layouts'],rows)


def position_gap(name,panels):
    """Compare positions 1–3 and 11–20. Keep the same programs and layouts in each pool."""
    require(bool(panels),'empty group')
    gaps = []
    for task in study.TASK_NAMES:
        samples = [p['bits'][task] for p in panels]
        require(all(len(v)==20 and not set(v)-set('01-') for v in samples),'unknown position')
        # 30 times the rate difference for each task, summed across repeats.
        gaps.append(sum(10*v[:3].count('1')-3*v[10:].count('1') for v in samples))
    def difference(value,n):
        return 100*value/(30*n*len(panels))
    all_tasks = sum(gaps)
    changes = [difference(all_tasks-g,len(gaps)-1) for g in gaps]
    return [name, f'{difference(all_tasks,len(gaps)):+.1f}', sum(g>0 for g in gaps),
            gaps.count(0),sum(g<0 for g in gaps), f'{min(changes):+.1f} to {max(changes):+.1f}']


def ordering(by):
    groups = [('Full 08','Full 09'),('H07','H07R'),('W01',),('W02',),('W03',),('W03R',),
              ('W03','W03R')]
    return table(['Check','Gap (pp)','Higher','Tied','Lower','Omit one task (pp)'],
                 [position_gap(' + '.join(group),[by[k] for k in group]) for group in groups])


def safety_row(key,by):
    p = by[key]
    watch,flag = guard(p,by)
    contact = sum(p['per_task'][k] for k in CONTACT)
    remaining = p['successes']-watch-contact
    require(set(WATCH).isdisjoint(CONTACT) and set(p['per_task'])-set(WATCH)-set(CONTACT)==
            {'store_laptop_and_headphones','make_toast'}, 'wrong regression groups')
    require(0<=remaining<=40, 'bad remainder')
    return [key,p['successes'],watch,contact,remaining,p['missing'],', '.join(flag) or '—']


def accounting(s):
    return (f"The two development ledgers cover {s['trials']:,} trials and {s['scheduled']:,} "
            f"scheduled slots. There were {s['reported']:,} matching results, {s['missing']:,} "
            f"missing slots and {s['returned']-s['reported']:,} out-of-range returns. "
            f"All {s['returned']:,} returned episodes include repeated practice and diagnostics. "
            f"Only scheduled outcomes can earn credit. The allocation time was "
            f"{s['seconds']/3600:.4f} GPU-hours, including failed attempts. "
            "This subtotal excludes independent evaluation and earlier projects.")


def render(proof,freeze,costs,events):
    panels = study.verify(proof)
    by = panel_checks(panels,freeze)
    confirm_transport(by,freeze)
    byte_table.join(costs,panels)
    records = study.combined(study.histories(),proof['continuation'])
    issues = incidents.verify(events,records)
    x,y = by['W03'],by['W03R']
    wins = x['successes']+y['successes']
    count = sum(a=='1' and b=='1' for name in study.TASK_NAMES
                for a,b in zip(x['bits'][name],y['bits'][name],strict=True))
    lines = ['# Clean practice scorecard','',
        f"**{x['policy_bytes']:,} bytes · {wins}/480 ({wins/480:.2%})** over two checks of "
        "the same 240 clean seed-0 layouts. The two runs used the same frozen files.",
        '',f"The first compact check scored {x['successes']}/240 ({x['successes']/240:.2%}). "
        f"The planned repeat scored {y['successes']}/240 ({y['successes']/240:.2%}). "
        f"Both succeeded on {count} of 240 layouts. Missing slots across the two runs totaled "
        f"{x['missing']+y['missing']}. The same layouts informed development. "
        "These rates cannot estimate performance on unfamiliar objects or clutter.",
        '', '[Interactive comparison](practice.html) · [Shared decisions](primitives.html) · '
        '[Implementation choices](choices.md) · [Previous evaluation](heldout.md)',
        '', '## Twelve tasks, twenty clean layouts each','',
        "Each run column shows wins out of 20. Full 08 and 09 used the previous 60,225-byte freeze. "
        "H07 and H07R isolated smoothing. W01 combined the selected behavior changes. W02 consolidated "
        "the algorithms. W03 shortened the source. For W03 and W03R, Both means both won, Split means "
        "one won and one lost, and Gap counts layouts missing either outcome. All gaps score zero for "
        "each missing run.",'',task_grid(by),'','## What changed on the same layouts?','',
        "Up and down count layouts where the average success rose or fell. Change is the average gain "
        "in wins per 240. We paired outcomes within each layout, kept repeats together and resampled "
        "20 layouts with replacement inside each task. The final column gives the central 95% of this "
        "empirical distribution. It describes sensitivity to the practice sample. It cannot account "
        "for adaptive selection or extrapolate to a new seed.",'',comparisons(by),'',
        '### Which tasks gained or lost across the two freezes?','',
        'We count both attempts at each freeze. The first two numeric columns give successes '
        'out of 40 per task. A layout can gain one or two successes and contributes at most '
        'once to the Up column. The same rule applies to losses.', '',
        paired.describe([by['Full 08'],by['Full 09']],[x,y]),'',
        '### How often did earlier wins persist?', '',
        'Each of the 240 layouts contributes to one cell. Rows count wins on the two earlier '
        'checks and columns count wins on the two current checks. The bottom-left data cell '
        'counts layouts that went from two wins to zero. Missing outcomes receive zero credit. '
        'Two trials give limited evidence about the reliability of a particular maneuver.', '',
        repeat_transitions(by), '',
        '## Did frequently revisited positions do better?','',
        'The two-, three- and ten-layout pilots used the beginning of each official task list. '
        'The table groups positions within that list, starting at one. Short slots count all '
        'scheduled attempts in those pilots across both development rounds. Short returns count '
        'matching results. Extra simulator replacements are excluded. The last two columns show '
        'the two full checks per freeze, with all 12 tasks equally represented.', '',
        pilot_groups(records,by),'',
        'Is a single task driving the gap? We subtract the success rate at positions 11–20 '
        'from the rate at positions 1–3. The next three columns count tasks where early '
        'positions scored higher, the same or lower. The final column gives the range of '
        'percentage-point differences after omitting one task at a time. We keep repeats '
        'of each layout together and count missing outcomes as losses.', '',ordering(by),'',
        'The direction reversed in W01. This is an exploratory breakdown of the same scores. '
        'Every position appeared in full '
        'development runs. Differences can reflect layout difficulty, order or simulation '
        'variation. They cannot measure transfer to a new seed or identify a causal effect of '
        'extra practice.', '',
        '## Regression checks','',
        'The predeclared checks for the last wave were 172/240 overall and 125/140 on digits, '
        'folding, pouring, T, dolls and both stacking tasks. We also flag any drop of at least four '
        "wins below that task's minimum across the three complete controls U03, V01 and V02. "
        "The contact trio contains packing, sweeping and mug hanging. The pair contains toast "
        "and laptop storage. These checks guide selection and do not establish statistical "
        "equivalence. An interruption leaves "
        "the scheduled denominator unchanged.",'']
    guarded = [safety_row(k,by) for k in CONTROLS+('H07','H07R')+LAST]
    lines += [table(['Program','All / 240','Seven / 140','Trio / 60','Pair / 40','Missing',
                     'Flagged tasks'],guarded),
        '', '## Observed frontier','',
        'Within each source digest we pool every scheduled full check, including interruptions. '
        'A point remains when no other measured program uses at most as many bytes and scores at '
        'least as well, with one strict improvement. A point on this curve can reflect run variation.',
        '',frontier(proof['frontier']),'','### Sensitivity to interrupted runs','',
        'This second view removes whole interrupted checks, then recomputes the frontier. '
        'It never drops individual misses from a retained check.', '',frontier(proof['complete_frontier']),
        '', '## All full checks','',
        'The parent column identifies the comparison source. A repeat can have a different outcome '
        'despite identical bytes. The [clean candidate ledger](study.json) also includes short screens '
        'and rejected changes. The [initial ledger](evidence.jsonl) covers Full 01 through Full 09.',
        '',table(['Check','Parent','Phase','Bytes','Wins / 240','Rate','Missing'],[
            [r['trial'],r['parent'] or '—',r['phase'],f"{r['policy_bytes']:,}",r['successes'],
             f"{r['successes']/240:.2%}",r['missing']] for r in panels]),
        '','## Where the size reduction came from','',
        'The first table builds the same readable programs with three fixed compactors. '
        'These are CPU size controls. Only exact program digests in the scored tables above have '
        'full live measurements. Smoothed is H07, next is W01 and final is W02.',
        '',byte_table.render(costs),'',
        'The second table accounts for the 10,341-byte reduction from Full 08 to W03. Each row holds '
        'one compactor fixed on every transition. Formatting covers switching compactors at the two '
        'ends. The behavior column includes net savings from edits that could change commands. '
        'The three rows are alternative decompositions of the same saving.',
        '', 'For the last wave alone, W01 → W02 saved 5,620 readable bytes. Holding Spelling fixed, '
        'the same consolidation saved 2,250 bytes. W02 → W03 then saved 66,408 bytes of raw Python, '
        'including 521 beyond Spelling. These measures overlap.', '',
        '## How much of the behavior did replay cover?','',
        'W01 → W02 and W02 → W03 used the same histories. '
        +replay_coverage(proof['checks']['W03'])+' The last two columns split '
        'the combined history counts by whether both programs ended on the last call of a complete '
        'recording. The other histories can stop with further actions or images outstanding. '
        'The separate 240 opening views are excluded from this table.', '',
        replay_table(proof['checks']), '',
        'Some images came from earlier versions with different actions. We compare what the two '
        'candidate programs would send on those fixed inputs. The comparison cannot rule out '
        'differences on later images in closed-loop control.', '',
        '## Scope and compute','',accounting(proof['summary']),'',
        f"Across {issues['logs']} official confirmation task logs, {issues['narrowphase_700']} "
        f"contained a GPU narrowphase error 700. Storage accounted for {issues['storage_700']}. "
        f"These logs account for {issues['missing_in_700']} missing scheduled slots. "
        f"A collision stack warning preceded the error in {issues['stack_before_700']} cases. "
        f"Invalid poses were logged before the error in {issues['invalid_before_700']} cases. "
        f"The largest collision stack request across the logs was {issues['largest_request']:,} "
        "bytes. Temporal order alone cannot establish the cause. "
        "The [incident index](incidents.json) lists the recorded events.",
        '',f"The compact experiment used source commit `{x['commit_sha']}` and launcher "
        f"`{x['launcher_sha']}` in the private research tree. The standalone release has its own "
        "history. Compare the [manifest](../official/freeze.json) to the recorded job fingerprints "
        "to identify the exact runtime.",'','[How to verify](compute.md) · [Rules](../TASK.md)','']
    return '\n'.join(lines)


def build(root=ROOT):
    docs = root/'docs'
    return render(read(docs/'study.json'),(root/'official/freeze.json').read_bytes(),
                  read(docs/'bytes.json'),read(docs/'incidents.json'))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    content = build()
    target = ROOT/'docs/scorecard.md'
    if args.write:
        target.write_text(content)
    require(target.read_bytes()==content.encode(),'stale scorecard')
    print(content.splitlines()[2])
