"""Unit tests and optional paired replay on authorized clean traces only."""

import argparse
import ast
import io
import json
from pathlib import Path
import runpy
import sys
import token
import tokenize
import unittest


tool = runpy.run_path(str(Path(__file__).resolve().parents[1]/"tools/shorten.py"))
shorten = tool['shorten']


def load(source):
    # Test runner only. The compactor never executes the submitted program.
    namespace = {}
    exec(source, namespace)
    return namespace['policy']


def numbers(source):
    return [p.string for p in tokenize.generate_tokens(io.StringIO(source).readline)
            if p.type == token.NUMBER]


class ShortenTest(unittest.TestCase):
    def check(self, source, *args):
        output, report = shorten(source)
        self.assertEqual((output, report), shorten(source))
        self.assertEqual(report['bytes']['locals'], len(output.encode()))
        self.assertEqual(numbers(output), numbers(source))
        self.assertEqual(load(output)(*args), load(source)(*args))
        return output, report

    def test_lexical(self):
        source = '''"""module docs"""
def policy(rgb):
    """discard me"""
    # comment
    text = "# ß" " ok"
    integer = 1 .bit_length()
    double = .20e+2 * 2. / 0x10
    return [integer, text, double, (rgb
        + 1 if rgb is not None else - -1), 1e-8, 4j]
'''
        out, _ = self.check(source, 7)
        self.assertIn('# ß', out)
        self.assertNotIn('discard me', out)
        self.assertNotIn('# comment', out)

    def test_formatted_strings(self):
        self.check('''def policy(number):
    """description"""
    return f"""{number = }
            {f'{number:.2f}'}"""
''', 7)

    def test_non_ascii(self):
        self.check('''def helper(entrée):
    π = "ß" ; derrière = str(entrée)
    return π + derrière
def policy(text): return helper(text)
''', 'a')

    def test_normalization(self):
        self.check("def helper(): return 3\ndef policy(): 𝕒 = 5; return helper() + 𝕒")

    def test_public_dunders(self):
        self.check("""class Wrapper:
    def __init__(self, value):
        self.__value = value
    def __call__(self):
        return self.__value
def policy(value): return Wrapper(value)()
""", 7)

    def test_closure_and_names(self):
        source = '''from math import sqrt as root
a = 30
def internal(argument=4, *, scale=7):
    offset = root(argument)
    def inner(scale, another=offset):
        return scale*another+a
    return [inner(scale=x) for x in range(scale)] + [offset]
def policy(rgb, instruction, memory):
    return internal(argument=rgb, scale=memory), internal()
'''
        out, report = self.check(source, 9, '', 2)
        self.assertIn('sqrt as root', out)
        self.assertIn('policy(rgb,instruction,memory)', out)
        self.assertIn('argument=', out)
        self.assertIn('scale=', out)
        self.assertIn('internal', report['helpers'])
        self.assertNotIn('offset', out)

    def test_scopes(self):
        self.check('''def policy(flag):
    def local(number):
        return number + total
    total = flag + 1
    return local(total), [total**2 for total in range(4)], total
''', 3)
        self.check('''def policy(arg):
    counter = arg
    def inc():
        nonlocal counter
        counter += 1
    inc()
    return counter
''', 4)

    def test_kwargs(self):
        self.check('''def call(longname):
    return longname
def policy(x):
    opts = dict(longname=x)
    return call(**opts)
''', 3)

    def test_arrays_and_methods(self):
        source = '''import numpy as np
import cv2
class Worker:
    def __init__(self):
        self.values = []
    def measure(self, values, axis):
        planes = cv2.split(values)
        self.values.append(np.max(planes[0], axis=axis))
        return self.values[-1].tolist()
def policy(matrix):
    pixels = np.asarray(matrix, dtype=np.uint8)
    return Worker().measure(pixels, axis=0)
'''
        out, _ = self.check(source, [[[1, 2, 3], [3, 4, 5]], [[2, 1, 5], [1, 7, 9]]])
        self.assertIn('numpy as np', out)
        self.assertIn('cv2.split', out)
        self.assertIn('.values', out)
        self.assertIn('axis=', out)

    def test_dynamic(self):
        source = '''def helper(longname):
    """read these docs"""
    return locals()['longname']
def policy(x):
    return helper.__doc__, globals()['helper'](x)
'''
        out, report = self.check(source, 6)
        self.assertFalse(report['helpers'] or report['names'])
        self.assertIn('longname', out)

    def test_suites(self):
        self.check('''class Empty:
    "empty"
def policy(flag):
    "doc"; number = 3
    if flag:
        if number:
            try: number = 1/0
            except ZeroDivisionError: number = 4
    else:
        number = 5;
        number += 1
    return number
''', True)

    def test_public_keyword_binding(self):
        source = 'def policy(rgb, instruction, memory): return instruction, memory, rgb'
        out, _ = shorten(source)
        self.assertEqual(load(out)(memory=3, rgb=1, instruction=2), (2, 3, 1))

    def test_no_code_packing(self):
        source = 'def policy(arg): return arg + 0.005*2**5'
        result, _ = self.check(source, 4)
        self.assertEqual(ast.dump(ast.parse(source)), ast.dump(ast.parse(result)))


def replay(path, traces):
    import cv2
    import numpy as np

    source = path.read_bytes().decode()
    output, report = shorten(source)
    assert numbers(source) == numbers(output)
    assert shorten(source) == (output, report)
    episodes = frames = commands = 0
    for folder in traces:
        files = sorted(folder.glob('*/*/records.jsonl'))
        assert files, folder
        for records in files:
            a, b = load(source), load(output)
            left = right = None
            episodes += 1
            for line in records.read_text().splitlines():
                row = json.loads(line)
                im = cv2.imread(str(records.parent/row['rgb']))[:, :, ::-1].copy()
                im.flags.writeable = False
                u, left = a(im, row['instruction'], left)
                v, right = b(im, row['instruction'], right)
                first, second = np.asarray(u), np.asarray(v)
                assert not len(u) or (first.shape == (len(u), 14) and np.isfinite(first).all())
                assert first.shape == second.shape and first.dtype == second.dtype
                assert first.tobytes() == second.tobytes(), (records, row['rgb'])
                assert (left is None) == (right is None)
                frames += 1
                commands += len(u)
                if left is None:
                    break
    assert episodes and frames
    print(report['bytes'], episodes, "traces,", frames, "paired calls,", commands, "commands")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', type=Path)
    parser.add_argument('traces', nargs='*', type=Path)
    args = parser.parse_args()
    if not unittest.main(argv=[sys.argv[0]], exit=False).result.wasSuccessful():
        sys.exit(1)
    if args.policy:
        replay(args.policy, args.traces)
