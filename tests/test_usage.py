"""Check portable use counts, module sizes and their link to the paired replay."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
import replay
import sharing


class Usage(unittest.TestCase):
    def test_spans(self):
        reports = json.loads((root/'docs/sharing.json').read_bytes())
        self.assertEqual(len(reports), 2)
        for record, version in zip(reports, ('expanded', 'consolidated'), strict=True):
            source = (root/'reference'/f'{version}.py').read_bytes()
            self.assertEqual(sha256(source).hexdigest(), record['policy_sha256'])
            self.assertEqual(len(source), record['policy_bytes'])
            fn = list(sharing.definitions(source, compile(source, version, 'exec')))
            hits = {}
            for (code, _), entry in zip(sorted(fn, key=lambda f: f[0].co_firstlineno),
                                        record['functions'], strict=True):
                group = set(entry['tasks'])
                self.assertLessEqual(group, replay.CLEAN)
                hits[id(code)] = group
            for key, value in sharing.summarize(fn, hits, len(source)).items():
                self.assertEqual(record[key], value)
            self.assertEqual(set(record['per_task']), replay.CLEAN)
            for key in ('calls', 'total', 'frames', 'complete', 'rows'):
                self.assertEqual(record[key], sum(t[key] for t in record['per_task'].values()))

    def test_replay(self):
        a, b = json.loads((root/'docs/sharing.json').read_bytes())
        parity = json.loads((root/'docs/parity.json').read_bytes())
        pair, = [p for p in parity if p['policy_sha256'] == [a['policy_sha256'], b['policy_sha256']]]
        self.assertEqual(a['per_task'], b['per_task'])
        self.assertEqual(pair['different'], 0)
        for r in a, b:
            self.assertEqual(pair['command_sha256'], [r['command_sha256']]*2)
            self.assertEqual(pair['rows'], [r['rows']]*2)
            self.assertEqual(pair['compared_calls'], r['calls'])
            for k in ('corpus_sha256', 'frames', 'total', 'complete'):
                self.assertEqual(r[k], pair[k])


if __name__ == '__main__':
    unittest.main()
