"""Only the practice write path may differ."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import mkdtemp, TemporaryDirectory
from types import SimpleNamespace
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.sample import build


def extract(source):
    tree = ast.parse(source)
    log, = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'log']
    standalone = ast.Module([log], [])
    f = {}
    exec(compile(standalone, 'model.py', 'exec'), globals(), f)
    log.body = []
    return ast.dump(tree), f['log']


class Recorder(unittest.TestCase):
    def test_lanes(self):
        for value in ([], [1, 1], [-1], [9, 10], [20], [False], range(4)):
            with self.assertRaises(ValueError):
                build(value)

    def test_first_batch_only(self):
        self.check_group(0)

    def test_second_batch_only(self):
        self.check_group(1)

    def check_group(self, group):
        base, _ = extract((ROOT / 'official/RGBCode/model.py').read_text())
        selected = tuple(10*group+i for i in (1, 5, 9))
        tree, logger = extract(build(selected))
        self.assertEqual(base, tree)
        with TemporaryDirectory() as tmp:
            for reset in range(3):
                adapter = SimpleNamespace(logs={}, record=tmp)
                for frame in range(3):
                    for lane in range(10):
                        im = np.full((480, 640, 3), [lane, reset, frame], dtype=np.uint8)
                        im.flags.writeable = False
                        q = [[0.] * 14] if frame < 2 else []
                        self.assertIsNone(logger(adapter, lane, im, f'view {lane}', q, not q))
                        self.assertEqual(len(q), int(frame < 2))
                if reset < group:
                    self.assertFalse(list(Path(tmp).glob('*/*')))
            folders = list(Path(tmp).iterdir())
            self.assertEqual(len(folders), 3)
            self.assertEqual(sorted(int(p.name.split('-')[0]) for p in folders), list(selected))
            for folder in folders:
                lane = int(folder.name.split('-')[0])
                records = (folder / 'records.jsonl').read_text().splitlines()
                self.assertEqual(len(records), 3)
                for step, line in enumerate(records):
                    row = json.loads(line)
                    rgb = cv2.imread(str(folder / row['rgb']))[:, :, ::-1]
                    self.assertTrue(np.all(rgb == [lane % 10, group, step]))
                    self.assertEqual(sha256(rgb.tobytes()).hexdigest(), row['image'])
                    self.assertEqual(row['end'], step == 2)


if __name__ == '__main__':
    unittest.main()
