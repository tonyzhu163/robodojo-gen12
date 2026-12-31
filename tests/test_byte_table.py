"""CPU build accounting. The CLI can independently regenerate the 24 outputs."""
import copy
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import byte_table as bt


class Sizes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = bt.replay.parse(bt.replay.regular(root/'docs/bytes.json'))

    def test_attribution(self):
        bt.check(self.table,root/'reference')
        for mode in bt.MODES[1:]:
            self.assertEqual(sum(bt.savings(self.table,mode).values()),10341)
        self.assertEqual(bt.savings(self.table,'lexicon'),
                         dict(formatting=741,algorithmic=6057,behavior=3543))
        with self.assertRaises(ValueError):
            bt.savings(self.table,'raw')

    def test_raw_pins(self):
        for section,key,value in [('raw','bytes',1),('tight','bytes',True),
                                  ('spelling','sha256','00'),('lexicon','extra',0)]:
            corrupt = copy.deepcopy(self.table)
            corrupt['expanded'][section][key] = value
            with self.assertRaises(ValueError):
                bt.check(corrupt,root/'reference')

    def test_link(self):
        panels = []
        def add(source,mode,trial,phase):
            p = self.table[source][mode]
            panels.append(dict(trial=trial,phase=phase,policy_bytes=p['bytes'],policy_sha256=p['sha256']))
        for name,trial,change in bt.LINEAGE:
            add(name,'raw',trial,'expand' if change=='behavior' else change)
        for name,mode,trial in bt.COMPACT:
            add(name,mode,trial,'formatting')
        bt.join(self.table,panels)
        panels[-1]['policy_bytes'] += 1
        with self.assertRaises(ValueError):
            bt.join(self.table,panels)


if __name__=='__main__':
    unittest.main()
