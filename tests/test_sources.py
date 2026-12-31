"""Audit the initial three forms and the current frozen pair. No simulator needed."""
import ast
import builtins
from functools import cache
import inspect
import math
import runpy
import struct
from unittest.mock import patch

import cv2
import numpy as np
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import frontier
import progress
import report
import stability
import lexicon
import tight


def source(phase):
    return root / dict(expand='reference/expanded.py', algorithmic='reference/consolidated.py',
                       current='reference/final.py', compact='official/RGBCode/policy.py')[phase]


@cache
def build(phase):
    text = source(phase).read_text(encoding='utf-8')
    if phase == 'current':
        return lexicon.shorten(text, lexicon.EXPRESSIONS)
    return tight.shorten(text)


def source_bytes(phase):
    if phase == 'formatting':
        return build('algorithmic')[0].encode()
    return source(phase).read_bytes()


class Bindings(unittest.TestCase):
    """Exercise Python lookup rules that an inverted syntax tree cannot check."""
    phase = 'algorithmic'

    @staticmethod
    def load_compact():
        # The initial compact is reproduced from its pinned readable input.
        namespace = {}
        exec(compile(source_bytes('formatting'), '<initial compact>', 'exec'), namespace)
        return namespace

    @classmethod
    def setUpClass(cls):
        cls.readable = runpy.run_path(str(source(cls.phase)))
        cls.compact = cls.load_compact()
        _, cls.names = build(cls.phase)
        if cls.phase == 'current':
            cls.names = cls.names['base']

    def test_defaults(self):
        def values(f):
            result = []
            for v in f.__defaults__ or ():
                if isinstance(v, np.ndarray):
                    result.append((v.shape, v.dtype, v.tobytes()))
                else:
                    result.append((type(v), struct.pack('>d', v) if type(v) is float else v))
            return f.__code__.co_argcount, result, f.__kwdefaults__
        for name, f in self.readable.items():
            if inspect.isfunction(f):
                self.assertEqual(values(f), values(self.compact[self.names['module'][name]]), name)
        for name, f in vars(self.readable['Motion']).items():
            if inspect.isfunction(f):
                cls = self.compact[self.names['module']['Motion']]
                other = getattr(cls, self.names['members'].get(name, name))
                self.assertEqual(values(f), values(other), name)

    def test_wrist_wrap(self):
        # Capture the same stub in a module alias and a qualified attribute.
        with patch.object(cv2, 'minAreaRect', return_value=((0., 0.), (2., 1.), -0.)):
            small = self.load_compact()
            for fn in self.readable['long_side'], small[self.names['module']['long_side']]:
                theta = fn(None)[-1]
                self.assertEqual(math.atan2(theta, -1.), -math.pi)

    def test_grasp(self):
        def exercise(m, names):
            invoke = lambda key: getattr(m, names.get(key, key))
            queues = [invoke('park')()]
            for side in (-1, 1):
                a, b = (.16*side,-.14,.04,0), (.08*side,-.15,.04,0)
                result = invoke('transfer')(a, b, .037)
                self.assertTrue(result)
                # The current Motion returns its whole delivery, including the park.
                queues.append(result if self.phase == 'current' else invoke('park')())
            return [np.asarray(q, dtype='<f8').tobytes() for q in queues]
        args = ('place',) if self.phase == 'current' else ()
        full = exercise(self.readable['Motion'](*args), {})
        short = exercise(self.compact[self.names['module']['Motion']](*args), self.names['members'])
        self.assertEqual(full, short)


class CurrentBindings(Bindings):
    phase = 'current'

    @staticmethod
    def load_compact():
        return runpy.run_path(str(source('compact')))


class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (root/'docs/evidence.jsonl').open() as handle:
            cls.rows = list(report.records(map(json.loads, handle)))
        cls.panels = stability.series(progress.panels(cls.rows),
                                      json.loads((root/'docs/parity.json').read_bytes()))
        cls.stages = [p for p in cls.panels if p['phase'] != 'repeat']

    def test_records(self):
        self.assertEqual([p['phase'] for p in self.stages], ['expand', 'algorithmic', 'formatting'])
        for p in self.stages:
            raw = source_bytes(p['phase'])
            self.assertEqual(len(raw), p['size'])
            self.assertEqual(sha256(raw).hexdigest(), p['digest'])
        self.assertTrue(all(p['complete'] for p in self.stages))
        # Archived verbatim from dd862980b0c7eb9ab68fbc21e6d3b68760ed8e30.
        freeze = (root/'reference/initial-freeze.json').read_bytes()
        pin = json.loads(freeze)
        last = self.stages[-1]
        checksum = sha256(freeze).hexdigest()
        for r in self.rows:
            if r['policy_sha256'] == last['digest']:
                self.assertEqual(r['commit_sha'], r['launcher_sha'])
                for job in r['jobs'].values():
                    self.assertEqual(job['freeze_sha256'], checksum)
                    self.assertRegex(job['manifest_sha256'], '^[0-9a-f]{64}$')
        self.assertEqual((pin['files']['policy.py'], pin['policy_bytes']), (last['digest'], last['size']))

    def test_rebuild(self):
        original = source_bytes('formatting')
        self.assertEqual(sha256(original).hexdigest(), self.stages[-1]['digest'])
        compact, _ = build('current')
        raw = source('compact').read_bytes()
        self.assertEqual(compact.encode(), raw)
        checkpoint = json.loads((root/'docs/checkpoint.json').read_bytes())
        pin = json.loads((root/'official/freeze.json').read_bytes())
        readable = source('current').read_bytes()
        self.assertEqual(checkpoint['source'], source('current').relative_to(root).as_posix())
        self.assertEqual(checkpoint['source_bytes'], len(readable))
        self.assertEqual(checkpoint['policy_bytes'], len(raw))
        self.assertEqual(pin['policy_bytes'], len(raw))
        self.assertEqual(pin['files']['policy.py'], sha256(raw).hexdigest())
        self.assertEqual(checkpoint['parity']['policy_sha256'],
                         [sha256(v).hexdigest() for v in (readable, raw)])

    def test_size_control(self):
        # Apply one compactor to both inputs. The extra build has CPU evidence only.
        output = build('expand')[0].encode()
        self.assertEqual(len(output), 63345)
        checks = json.loads((root/'docs/parity.json').read_bytes())
        signatures = {}
        for phase, digest in [('expand', sha256(output).hexdigest()),
                              ('algorithmic', self.stages[-1]['digest'])]:
            policy = sha256(source(phase).read_bytes()).hexdigest()
            row, = [r for r in checks if r['policy_sha256'] == [policy, digest]]
            self.assertEqual(row['different'], 0)
            self.assertEqual(row['command_sha256'][0], row['command_sha256'][1])
            signatures[phase] = (row['corpus_sha256'], row['command_sha256'], row['rows'])
        self.assertEqual(signatures['expand'], signatures['algorithmic'])

    def test_opening(self):
        openings = json.loads((root/'docs/opening.json').read_bytes())
        self.assertEqual(len(openings), 2)
        for r, a, b in zip(openings, self.stages[:-1], self.stages[1:], strict=True):
            self.assertEqual(r['policy_sha256'], [a['digest'], b['digest']])
            self.assertEqual(r['corpus_sha256'], openings[0]['corpus_sha256'])
            self.assertEqual(r['common_output_sha256'], openings[0]['common_output_sha256'])
            self.assertRegex(r['common_output_sha256'], '^[0-9a-f]{64}$')
            self.assertEqual(r['output_sha256'], [r['common_output_sha256']]*2)
            self.assertEqual((r['frames'], r['decisions'], r['compared_calls']), (240, 240, 480))
            self.assertEqual(r['different'], 0)
            self.assertEqual(r['ended'], [0, 0])
            self.assertEqual(r['rows'], [r['rows'][0]]*2)
            self.assertGreater(r['rows'][0], 12*240)

    def test_interface(self):
        # A source-change alarm for this program. It does not sandbox arbitrary code.
        permitted = set('StopIteration abs all any enumerate float int len list map max min '
                        'next range round set sorted sum zip'.split())
        phases = [p['phase'] for p in self.stages] + ['current', 'compact']
        for phase in phases:
            tree = ast.parse(source_bytes(phase))
            # Check additional builtins on the emitted code
            # and bind every use to its named call in the canonical source.
            extra = set()
            if phase in ('current', 'compact'):
                canonical = tree
                if phase == 'compact':
                    raw = source_bytes(phase).decode()
                    canonical = lexicon.restore(raw, json.loads(json.dumps(build('current')[1])))
                    named = tight.prepared(ast.parse(tight.lexical.strip_docs(
                        source_bytes('current').decode())))
                    self.assertEqual(ast.dump(named), ast.dump(canonical))
                wanted = {'bool':1, 'tuple':2, 'divmod':1, 'filter':1}
                for key, count in wanted.items():
                    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                             and isinstance(n.func, ast.Name) and n.func.id == key]
                    self.assertEqual(len(calls), count)
                    extra.update(n.func for n in calls)
                uses = [(fn.name, ast.unparse(call)) for fn in canonical.body
                        if isinstance(fn, ast.FunctionDef) for call in ast.walk(fn)
                        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                        and call.func.id in wanted]
                self.assertCountEqual(uses, [
                    ('dolls', 'filter(None, map(doll_shape, cs))'), ('grasp_cycle', 'bool(settle)'),
                    ('blocks', 'tuple(map(float, ((i - 360) / 650 * scale, '
                     '((j - 264) / 650 + 0.41) * scale - 0.41, d, scores[j, i])))'),
                    ('mug_contours', 'divmod(np.argmax(dist - np.arange(160)[:, None] * 0.08), 160)'),
                    ('mug_contours', 'tuple(poly.clip(0, 159).T[::-1])')])
            api, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'policy']
            self.assertEqual([a.arg for a in api.args.args], ['rgb', 'instruction', 'memory'])
            for n in ast.walk(tree):
                if isinstance(n, ast.ImportFrom):
                    self.assertEqual(n.level, 0)
                    self.assertIn(n.module, {'numpy', 'cv2', 'math'})
                if isinstance(n, ast.Import):
                    self.assertLessEqual({a.name for a in n.names}, {'numpy', 'cv2', 'math'})
                if isinstance(n, ast.Name) and n.id in vars(builtins) and n not in extra:
                    self.assertIn(n.id, permitted)
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    self.assertNotIn(n.value, frontier.TASKS.values())
                if isinstance(n, ast.Attribute):
                    self.assertFalse(n.attr.startswith('__'))
                    self.assertNotIn(n.attr, {'imread', 'imwrite', 'load', 'save', 'fromfile',
                                              'VideoCapture', 'FileStorage', 'random', 'dnn'})


if __name__ == '__main__':
    unittest.main()
