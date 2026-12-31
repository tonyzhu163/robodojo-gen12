"""Checks for the clean development repeat table."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import stability as st


def panel(num, size, phase, key, start):
    return dict(label=f'P{num:02}', size=size, phase=phase, digest=key*64,
                bits=[start.ljust(20, '0') for _ in st.TASKS])


def pair(a, b):
    return dict(policy_sha256=[a*64, b*64], rows=[30]*2, compared_calls=15,
                command_sha256=['0'*64]*2, corpus_sha256='9'*64, different=0,
                per_task={t: dict(different=0, total=1) for t in st.TASKS.values()})


class Stability(unittest.TestCase):
    def setUp(self):
        self.group = [panel(1, 123, 'expand', 'f', '000-'), panel(2, 250, 'expand', 'a', '1101'),
                      panel(3, 250, 'repeat', 'a', '111-'), panel(4, 210, 'algorithmic', 'b', '1000'),
                      panel(5, 176, 'formatting', 'c', '1100')]
        self.checks = [pair('a', 'b'), pair('b', 'c')]

    def test_status(self):
        p = st.series(self.group, self.checks)
        self.assertEqual(len(p), 4)
        self.assertEqual(next(st.outcomes(p))[1], [3, 3, 1, 2, 1, 2, 16, 1])
        self.assertIn('| **Total** | 36 | 36 | 12 | 24 | 12 | 24 | 192 | 12 |', st.table(p))
        self.assertEqual(len(st.series(self.group[:3], [])), 2)
        with self.assertRaises(ValueError):
            st.series(self.group[:2], [])

    def test_mismatches(self):
        for k, v in [('rows', [30, 29]), ('compared_calls', 0), ('corpus_sha256', '6'*64),
                     ('command_sha256', ['7'*64]*2), ('different', 1), ('per_task', {})]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                st.series(self.group, [self.checks[0], dict(self.checks[1], **{k: v})])
        for pairs in [self.checks[:1], self.checks + self.checks]:
            with self.assertRaises(ValueError):
                st.series(self.group, pairs)
        self.group[2]['digest'] = '1'*64
        with self.assertRaises(ValueError):
            st.series(self.group, self.checks)


if __name__ == '__main__':
    unittest.main()
