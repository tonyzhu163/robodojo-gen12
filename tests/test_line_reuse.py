"""Run with Python 3.12. Optionally supply the private consolidated line report."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
try:
    import line_reuse as lines
finally:
    sys.path.pop(0)


def compile_fixture(source):
    raw = source.encode()
    code = compile(raw, '<fixture>', 'exec')
    codes, mapping = lines.index(raw, code)
    return code, codes, mapping


class Coverage(unittest.TestCase):
    def test_different_branches_are_not_shared(self):
        code, codes, mapping = compile_fixture('''def choose(task):
    """Private documentation."""
    # not executed
    if task == "a":
        return "é"    # one task
    return "b"

def never():
    return 0
''')
        env = {}
        exec(code, env)
        hits = defaultdict(set)
        with lines.monitor(codes) as seen:
            for task in ('a', 'a', 'b'):
                seen.clear()
                env['choose'](task)
                for n in seen:
                    hits[n].add(task)
        data = lines.summarize(mapping, hits)
        self.assertEqual(set(data['lines']), {4, 5, 6, 9})
        self.assertEqual([data['lines'][n]['tasks'] for n in (4, 5, 6, 9)],
                         [['a', 'b'], ['a'], ['b'], []])
        self.assertEqual(data['lines'][5]['token_bytes'], len('return"é"'.encode()))
        self.assertEqual(data['functions']['choose']['shared_lines'], 1)
        self.assertEqual(data['totals']['unseen_lines'], 1)
        self.assertEqual(data['totals']['filtered_shared_lines'], 0)
        self.assertEqual(data['totals']['filtered_lines'], 3)

    def test_generator_memory_and_import_only_helper(self):
        code, codes, mapping = compile_fixture('''def boot():
    return 123
constant = boot()
class Plans:
    @staticmethod
    def move():
        def second():
            return [[1.0] * 14]
        yield [[0.0] * 14]
        yield second()
def policy(rgb, instruction, memory):
    if memory is None:
        memory = Plans.move()
    return next(memory), memory
''')
        frame = np.zeros((1, 1, 3), dtype=np.uint8)
        call = dict(instruction='go', commands='', length=1, end=False)
        with lines.monitor(codes) as seen:
            info = lines.run(code, [frame]*2, [call]*2, seen)
            self.assertEqual(info['rows'], 2)
            self.assertTrue({8, 9, 10} <= seen)
            self.assertNotIn(2, seen)
            self.assertEqual(mapping[8][0], 'Plans.move')
            self.assertFalse({1, 3, 4, 5, 6, 7, 11} & mapping.keys())
            lines.run(code, [frame], [call], seen)
            self.assertIn(9, seen)
            self.assertFalse({2, 8, 10} & seen)

    def test_isolated_code_and_cleanup(self):
        source = 'def f(x): return 1 if x else 2\n'
        code, codes, mapping = compile_fixture(source)
        self.assertEqual(mapping, {1: ('f', len('return1ifxelse2'), True)})
        env = {}
        exec(compile(source, '<fixture>', 'exec'), env)
        api = sys.monitoring
        slots = [api.get_tool(i) for i in range(6)]
        with self.assertRaisesRegex(RuntimeError, 'stop'):
            with lines.monitor(codes) as seen:
                env['f'](False)
                self.assertFalse(seen)
                exec(code, env)
                env['f'](True)
                self.assertEqual(seen, {1})
                raise RuntimeError('stop')
        self.assertEqual(slots, [api.get_tool(i) for i in range(6)])
        seen.clear()
        env['f'](True)
        self.assertFalse(seen)

    def test_soft_keywords_only_count_as_syntax(self):
        source = """def f(value):
    match = value
    case = match
    result = (match, case)
    match result:
        case (
            1, 1
        ):
            return case
        case case:
            return match
"""
        code, _, mapping = compile_fixture(source)
        env = {}
        exec(code, env)
        self.assertEqual(env['f'](1), 1)
        self.assertEqual(env['f'](2), 2)
        for n in (2, 3, 4, 9, 11):
            self.assertFalse(mapping[n][2])
        _, conditional = lines.token_lines(source.encode())
        self.assertEqual(conditional, {5, 6, 10})

    def test_readable_coverage_scope(self):
        source = (ROOT/'reference/consolidated.py').read_text()
        _, _, mapping = compile_fixture(source)
        expected = json.loads((ROOT/'docs/sharing.json').read_bytes())[-1]
        functions = {row['name'] for row in expected['functions']}
        self.assertEqual({row[0] for row in mapping.values()}, functions)
        self.assertLessEqual(lines.ROLE.keys(), functions)
        self.assertEqual(len(lines.ROLE), sum(len(v.split()) for v in lines.ROLES.values()))
        for name in ('stack', 'arrange', 'pick_path', 'Motion.transfer'):
            self.assertIn(lines.ROLE[name], {'transfer_planner', 'goal_routines'})
        for name in ('episode', 'policy', 'Motion.go', 'ik', 'orient', 'objects', 'xy'):
            self.assertNotIn(lines.ROLE[name], {'transfer_planner', 'goal_routines'})

    def test_nested_expression_counts_once(self):
        code, codes, mapping = compile_fixture('''def choose():
    return sum(i for i in range(3))
''')
        env = {}
        exec(code, env)
        with lines.monitor(codes) as seen:
            self.assertEqual(env['choose'](), 3)
            self.assertEqual(seen, {2})
        self.assertEqual(mapping, {2: ('choose', len('returnsum(iforiinrange(3))'), True)})


def verify(path):
    """Cross-check a local report against the fixed function-entry evidence."""
    data = json.loads(path.read_bytes())
    source = (ROOT/'reference/consolidated.py').read_bytes()
    prior = json.loads((ROOT/'docs/sharing.json').read_bytes())[-1]
    assert data['policy_sha256'] == sha256(source).hexdigest()
    for k in ('corpus_sha256', 'policy_sha256', 'policy_bytes', 'command_sha256', 'per_task',
              'total', 'complete', 'frames', 'calls', 'rows'):
        assert data[k] == prior[k]
    assert data['total'] == 511
    _, _, mapping = compile_fixture(source.decode())
    possible = {f['name']: set(f['tasks']) for f in prior['functions']}
    hits = {}
    for key, row in data['lines'].items():
        hits[int(key)] = set(row['tasks'])
        assert hits[int(key)] <= possible[row['function']]
    rebuilt = lines.summarize(mapping, hits)
    for key, value in rebuilt.items():
        assert json.loads(json.dumps(value)) == data[key]
    assert set(data['functions']) == set(possible)
    assert all(data['functions'][name]['single_lines'] > 0 for name in ('stack', 'arrange'))
    print('Verified', data['total'], 'streams and', len(mapping), 'candidate lines')


if __name__ == '__main__':
    if len(sys.argv) == 2 and not sys.argv[1].startswith('-'):
        verify(Path(sys.argv.pop()))
    unittest.main()
