"""Physical lines reached on fixed clean RGB streams (trusted source, CPython 3.12).

Use the sharing.py command in docs/compute.md with this script and the readable
consolidated source. The corresponding docs/sharing.json entry must match.
A line can contain distinct expressions. These observations measure neither
branch equivalence nor causal task transfer.
"""
import argparse
import ast
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tokenize
from types import CodeType

import cv2
import replay
import sharing


# Explicit, inspectable strata for reference/consolidated.py. "other" is a
# residual, not a claim that every unlisted helper performs goal reasoning.
ROLES = {
    'dispatch_buffer': 'policy episode observe Motion.__init__ Motion.take',
    'interpolate_park': 'ease ramp Motion.go Motion.follow Motion.both Motion.park',
    'kinematics': 'ik orient arm_span tool_pitch jaw',
    'geometry': 'xy uv heading perp axes grid_xy flat metric metric32 azimuth gap_xy cost one_arm',
    'image_utilities': 'visible hsv morph outlines long_side regions circle_fit',
    'object_readout': 'footprint objects labels_for rims pieces cubes tabletop roofs blocks dish_centers dishes',
    'transfer_planner': 'Motion.transfer pick_path',
    'goal_routines': 'stack arrange fold nudge pour pack sweep hang toast store_gear',
}
ROLE = {name: role for role, names in ROLES.items() for name in names.split()}


def token_lines(source):
    """UTF-8 bytes in tokens, excluding padding, comments, headers and docstrings."""
    text = source.decode('utf-8')
    excluded = defaultdict(list)
    conditional = set()
    case_tokens, patterns = [], []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Match):
            conditional.add(node.lineno)
            patterns.extend((c.pattern.lineno, c.pattern.col_offset) for c in node.cases)
        if isinstance(node, (ast.IfExp, ast.BoolOp)):
            conditional.update(range(node.lineno, node.end_lineno + 1))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0]
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            for line in range(start, first.lineno):
                excluded[line].append((0, sys.maxsize))
            excluded[first.lineno].append((0, first.col_offset))
            if ast.get_docstring(node, clean=False) is not None:
                for line in range(first.lineno, first.end_lineno + 1):
                    excluded[line].append((0, first.end_col_offset if line == first.end_lineno else sys.maxsize))

    sizes = Counter()
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type in (tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT, tokenize.NL,
                      tokenize.NEWLINE, tokenize.ENDMARKER):
            continue
        line, col = t.start
        # tokenize uses character columns, AST offsets count UTF-8 bytes.
        if any(lo <= len(t.line[:col].encode()) < hi for lo, hi in excluded.get(line, ())):
            continue
        if t.type == tokenize.NAME:
            if t.string in ('if', 'elif', 'else', 'for', 'while', 'try', 'except'):
                conditional.add(line)
            elif t.string == 'case':
                case_tokens.append((line, len(t.line[:col].encode())))
        for i, part in enumerate(t.string.split('\n')):
            if part:
                sizes[line + i] += len(part.encode())
    # match_case lacks a lineno. The last "case" before the AST pattern is
    # its keyword, even for a parenthesized pattern or "case case:" capture.
    for start in patterns:
        keyword, _ = max(pos for pos in case_tokens if pos < start)
        conditional.add(keyword)
    return sizes, conditional


def index(source, program):
    """Assign each candidate line to one enclosing function or method."""
    sizes, conditional = token_lines(source)
    codes, owners = [], {}
    for func, _ in sharing.definitions(source, program):
        stack = [func]
        while stack:
            code = stack.pop()
            codes.append(code)
            stack.extend(c for c in code.co_consts if isinstance(c, CodeType))
            for _, _, n in code.co_lines():
                if n in sizes:
                    replay.require(owners.setdefault(n, func.co_qualname) == func.co_qualname,
                                   'overlapping definitions')
    return codes, {n: (owners[n], sizes[n], n in conditional) for n in sorted(owners)}


@contextmanager
def monitor(codes):
    """Only the local code objects, never a process-wide LINE subscription."""
    api = sys.monitoring
    slot = next(i for i in range(6) if api.get_tool(i) is None)
    event = api.events.LINE
    seen = set()

    def line(code, number):
        seen.add(number)

    api.use_tool_id(slot, 'line_reuse')
    try:
        api.register_callback(slot, event, line)
        for code in codes:
            api.set_local_events(slot, code, event)
        yield seen
    finally:
        for code in codes:
            api.set_local_events(slot, code, 0)
        api.register_callback(slot, event, None)
        api.free_tool_id(slot)


def run(program, images, calls, seen):
    def frames():
        # replay.run executes the module before asking for the first image.
        # Discard even the helper calls made by module-level initializers.
        seen.clear()
        yield from images

    return replay.run(program, frames(), calls)[1]


def summarize(lines, hits):
    counts = defaultdict(Counter)
    roles = defaultdict(Counter)
    all_lines = Counter()
    detail = {}
    for n, (name, size, conditional) in lines.items():
        tasks = sorted(hits.get(n, ()))
        group = ('unseen', 'single', 'shared')[min(2, len(tasks))]
        role = ROLE.get(name, 'other')
        detail[n] = dict(function=name, tasks=tasks, token_bytes=size, conditional=conditional)
        for totals in (all_lines, counts[name], roles[role]):
            totals['lines'] += 1
            totals['token_bytes'] += size
            totals[group + '_lines'] += 1
            totals[group + '_token_bytes'] += size
            if not conditional:
                totals['filtered_lines'] += 1
                totals['filtered_token_bytes'] += size
                totals['filtered_' + group + '_lines'] += 1
                totals['filtered_' + group + '_token_bytes'] += size
    return dict(lines=detail, totals=all_lines, roles=roles,
                functions={name: dict(role=ROLE.get(name, 'other'), **c) for name, c in counts.items()},
                accounting='One physical function-body line with bytecode line mapping and tokens. '
                           'Nested code folds into its outer function or method once. '
                           'UTF-8 token bytes omit padding, comments, headers and docstrings. '
                           'Shared means LINE events in at least two distinct tasks. Missing counts are zero. '
                           'Filtered omits if/elif/else/for/while/case/match/try/except keyword lines '
                           'and spans of boolean and conditional expressions.',
                scope='Fixed RGB inputs including prefixes. Same-line execution need not mean the same '
                      'branch or behavior. No inference of success, transfer or necessity.')


def measure(root, policy, expected, partial=(), empty=()):
    source = replay.regular(policy)
    digest = sha256(source).hexdigest()
    reports = replay.parse(replay.regular(Path(__file__).resolve().parents[1]/'docs/sharing.json'))
    prior, = [r for r in reports if r['policy_sha256'] == digest and r['corpus_sha256'] == expected]
    signature, recordings = sharing.inventory(root, partial, empty, expected)
    program = compile(source, '<policy>', 'exec')
    codes, lines = index(source, program)
    hits = defaultdict(set)
    counts = {task: Counter() for task in replay.CLEAN}
    commands = sha256()
    with monitor(codes) as seen:
        for task, folder, calls in recordings:
            images = [replay.frame(folder, row) for row in calls]
            info = run(program, images, calls, seen)
            for n in seen:
                hits[n].add(task)
            commands.update(bytes.fromhex(info['sha256']))
            complete = calls[-1]['end'] and info['ended'] and info['calls'] == len(calls)
            counts[task].update(total=1, frames=len(calls), calls=info['calls'],
                                rows=info['rows'], complete=int(complete))
    evidence = dict(policy_sha256=digest, policy_bytes=len(source), corpus_sha256=signature,
                    command_sha256=commands.hexdigest(), per_task=counts, **sum(counts.values(), Counter()))
    replay.require(all(prior[k] == v for k, v in evidence.items()), 'ordered replay changed')
    return dict(**evidence, **summarize(lines, hits))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path)
    parser.add_argument('policy', type=Path)
    parser.add_argument('--expect-corpus', required=True)
    parser.add_argument('--partial', action='append', default=[])
    parser.add_argument('--empty', action='append', default=[])
    args = parser.parse_args()
    cv2.setNumThreads(1)
    result = measure(args.runs, args.policy, args.expect_corpus, args.partial, args.empty)
    print(json.dumps(result, sort_keys=True))
