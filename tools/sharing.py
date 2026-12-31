"""Measure observed function reuse on archived clean RGB calls with Python 3.12.

Only trusted programs. The archive excludes surveys and includes recorded
prefixes, as in corpus.py. A task is credited only on entry to the function
body, not on static references, generator creation, or generator resumption.
"""
import argparse
import ast
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import CodeType

import cv2

import corpus
import replay


def definitions(source, code):
    """Pair top-level functions and class methods with their compiled code."""
    lines = source.splitlines(keepends=True)
    spans = {}

    def collect(body, prefix=''):
        for node in body:
            if isinstance(node, ast.ClassDef):
                collect(node.body, prefix + node.name + '.')
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                first = min([node.lineno] + [d.lineno for d in node.decorator_list])
                size = sum(map(len, lines[first-1:node.end_lineno]))
                spans[prefix + node.name, first] = size

    collect(ast.parse(source.decode('utf-8')).body)
    stack = [code]
    while stack:
        parent = stack.pop()
        for child in parent.co_consts:
            if isinstance(child, CodeType):
                stack.append(child)
                key = child.co_qualname, child.co_firstlineno
                if key in spans:
                    yield child, spans.pop(key)
    replay.require(not spans, 'unmapped function definitions')


@contextmanager
def monitor(functions):
    """Use local events only on these code objects. Release the slot on error."""
    api = sys.monitoring
    slot = next(i for i in range(6) if api.get_tool(i) is None)
    event = api.events.PY_START
    seen = set()

    def enter(code, offset):
        seen.add(id(code))

    api.use_tool_id(slot, 'sharing')
    try:
        api.register_callback(slot, event, enter)
        for code, _ in functions:
            api.set_local_events(slot, code, event)
        yield seen
    finally:
        for code, _ in functions:
            api.set_local_events(slot, code, 0)
        api.register_callback(slot, event, None)
        api.free_tool_id(slot)


def inventory(root, partial, empty, expected):
    archive, recordings = {}, []
    for name, digest, entries in corpus.inputs(root, partial, empty):
        archive[name] = dict(trace_sha256=digest, partial=name in partial, episodes=len(entries))
        for key, folder, calls, _ in entries:
            _, task, _ = key.split('/')
            recordings.append((task, folder, calls))
    signature = sha256(json.dumps(archive, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    replay.require(signature == expected, 'archive digest changed')
    replay.require({task for task, _, _ in recordings} == replay.CLEAN, 'incomplete task scope')
    return signature, recordings


def summarize(functions, hits, size):
    groups = {k: dict(functions=0, bytes=0) for k in ('unseen', 'single_task', 'multi_task')}
    details = []
    for code, length in sorted(functions, key=lambda item: item[0].co_firstlineno):
        tasks = sorted(hits[id(code)])
        group = groups[('unseen', 'single_task', 'multi_task')[min(2, len(tasks))]]
        group['functions'] += 1
        group['bytes'] += length
        details.append(dict(name=code.co_qualname, line=code.co_firstlineno, bytes=length, tasks=tasks))
    residual = size - sum(g['bytes'] for g in groups.values())
    replay.require(residual >= 0, 'overlapping function spans')
    return dict(functions=details, groups=groups, module_bytes=residual)


def measure(root, policy, expected, partial=(), empty=()):
    signature, recordings = inventory(root, partial, empty, expected)
    source = replay.regular(policy)
    code = compile(source, '<policy>', 'exec')
    functions = list(definitions(source, code))
    hits = {id(fn): set() for fn, _ in functions}
    totals = Counter()
    counts = {task: Counter() for task in replay.CLEAN}
    stream = sha256()
    with monitor(functions) as seen:
        for task, folder, calls in recordings:
            frames = [replay.frame(folder, row) for row in calls]
            seen.clear()
            _, info = replay.run(code, frames, calls)
            for key in seen:
                hits[key].add(task)
            complete = calls[-1]['end'] and info['ended'] and info['calls'] == len(calls)
            numbers = dict(total=1, frames=len(calls), calls=info['calls'], rows=info['rows'],
                           complete=int(complete))
            counts[task].update(numbers)
            totals.update(numbers)
            stream.update(bytes.fromhex(info['sha256']))
    return dict(policy_sha256=sha256(source).hexdigest(), policy_bytes=len(source),
                corpus_sha256=signature, command_sha256=stream.hexdigest(), per_task=counts,
                **totals, **summarize(functions, hits, len(source)),
                scope='Fixed RGB replay, including prefixes. Entry does not imply branch coverage or success.',
                accounting='Whole UTF-8 lines from first decorator or def through body end, including nested code once. Remaining bytes are module_bytes.')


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
