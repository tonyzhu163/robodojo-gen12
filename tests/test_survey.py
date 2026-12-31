"""Test the survey logger in isolation without the simulator."""
import ast
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp
from types import SimpleNamespace
import unittest

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.survey import build


def extract(model):
    code = ast.parse(model)
    cls, = [node for node in code.body if isinstance(node, ast.ClassDef)]
    log, = [node for node in cls.body if getattr(node, "name", None) == "log"]
    cls.body.remove(log)
    return ast.dump(code), log


class Survey(unittest.TestCase):
    def test_write_only(self):
        base, original = extract((ROOT / "official/RGBCode/model.py").read_text())
        changed, log = extract(build())
        self.assertEqual(base, changed)
        self.assertEqual(ast.dump(original.args), ast.dump(log.args))
        scope = dict(cv2=cv2, Path=Path, json=json, sha256=hashlib.sha256, mkdtemp=mkdtemp)
        exec(compile(ast.Module([log], []), "model.py", "exec"), scope)
        with TemporaryDirectory() as directory:
            model = SimpleNamespace(logs={}, record=directory)
            expected = {}
            for reset in range(2):
                model.logs = {}
                for step in range(4):
                    for lane in range(10):
                        rgb = np.full((480, 640, 3), [step, reset, lane], dtype=np.uint8)
                        rgb.flags.writeable = False
                        text = f"read {reset} {lane}"
                        if step == 1:
                            expected[text] = hashlib.sha256(rgb.tobytes()).hexdigest()
                        self.assertIsNone(scope["log"](model, lane, rgb, text, [], step == 3))
            seen = {}
            for folder in Path(directory).iterdir():
                self.assertEqual({p.name for p in folder.iterdir()}, {"view.png", "view.json"})
                row = json.loads((folder / "view.json").read_text())
                self.assertEqual(row["call"], 1)
                saved = cv2.imread(str(folder / row["rgb"]))[:, :, ::-1]
                self.assertEqual(hashlib.sha256(saved.tobytes()).hexdigest(), row["image"])
                self.assertNotIn(row["instruction"], seen)
                seen[row["instruction"]] = row["image"]
            self.assertEqual(seen, expected)


if __name__ == "__main__":
    unittest.main()
