"""Lexical, namespace and numerical regressions for the Gen12 source build."""
from pathlib import Path
import struct
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import tight


def load(source):
    values = {}
    exec(compile(source, '<test>', 'exec'), values)
    return values


class Tight(unittest.TestCase):
    def compare(self, source, *arguments):
        small, info = tight.shorten(source)
        self.assertEqual((small, info), tight.shorten(source))
        self.assertEqual(info['bytes'], dict(source=len(source.encode()), output=len(small.encode())))
        self.assertEqual(load(small)['policy'](*arguments), load(source)['policy'](*arguments))
        return small, info

    def test_scope_and_keywords(self):
        self.compare("""
from math import atan2
def function(a, span=8):
    return a + span
def policy(rgb, instruction, memory):
    values = [function(i, span=rgb) for i in range(6)]
    def nested(function):
        def deeper(x):
            return x + function
        return sorted([deeper(i) for i in values], key=lambda x: -x)
    return nested(1), (atan2(0,-1), memory, [x for x in values if x])
""", 3, 'x', None)

    def test_defaults_do_not_capture_a_method(self):
        # A class body may look up an earlier method before a module alias.
        src = """
class Motion:
    def drive(self):
        return None
    def transfer(self, side=None, tilt=False):
        return side, tilt
def policy(rgb, instruction, memory):
    m = Motion()
    values = [None, None, None, None, None, False, False, False, False, False]
    return m.transfer(), values
"""
        _, info = self.compare(src, 1, '', [])
        for value in ('None', 'False'):
            self.assertNotIn(info['module'][info['library'][value]], info['members'].values())

    def test_literals(self):
        values = ('0.', '-0.', '1.', '1', '1e-5', '1e-12', '.543', '1.234567890123456')
        source = 'def policy():return [' + (','.join(values) + ',') * 40 + ']\n'
        result, _ = self.compare(source)
        def bits(s):
            return [(type(v), struct.pack('>d', v)) for v in load(s)['policy']()]
        self.assertEqual(bits(source), bits(result))

    def test_positional_method_spelling(self):
        src = """
import numpy as np
def policy(rgb, instruction, memory):
    out = []
    a = np.array(rgb).reshape(2, 2)
    out.append(a.max())
    out.append(a.max(1).tolist())
    out.append(a.max())
    out.append(a.max(0).tolist())
""" + "    out.append(a.max())\n" * 13 + """    return out, memory
"""
        _, info = self.compare(src, [1, 2, 3, 4], 'test', None)
        self.assertLessEqual({'max', 'append'}, info['methods'].keys())

    def test_unresolved_keyword(self):
        src = """
def choose(value, second=1):
    return value + second
def policy(rgb, instruction, memory):
    alias = choose
    return alias(rgb, second=2), choose(rgb, second=1)
"""
        self.compare(src, 4, None, None)

    def test_named_class_arguments(self):
        self.compare("""
class Motion:
    def transfer(self, target, count=3):
        return [target]*count
def policy(rgb, instruction, memory):
    m = Motion()
    return m.transfer(rgb, count=memory)
""", 'left', '', 2)

    def test_signed_zero_branch(self):
        src = """
from math import atan2
def policy(a, b, c):
    return atan2(a + -90. * (b < c), -1)
"""
        self.compare(src, -0., 2, 1)

    def test_queue_boundaries(self):
        src = """
def chunks(data):
    for x,y in data:
        im = yield x,y
        if im:
            yield 0
def policy(rgb, instruction, memory):
    m = chunks([(1,2),(3,4)])
    return next(m), m.send(rgb), next(m), sum(v for v in (2,3,4))
"""
        self.compare(src, True, 'input', None)

    def test_no_dynamic_names(self):
        for example in ('globals()', 'getattr(rgb, instruction)', 'rgb.__class__',
                        'f"{rgb}"', 'memory(**rgb)'):
            with self.subTest(example=example), self.assertRaises(ValueError):
                tight.shorten('def policy(rgb, instruction, memory):return ' + example)
        for src in ('import numpy as np\ndef policy(np):return np.sum()',
                    'class Motion:\n def take(self):return []\ndef policy(x):return x.take()'):
            with self.assertRaises(ValueError):
                tight.shorten(src)

    def test_no_build_time_execution(self):
        result, _ = tight.shorten('def policy():return 1/0\n')
        with self.assertRaises(ZeroDivisionError):
            load(result)['policy']()


if __name__ == '__main__':
    unittest.main()
