import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frontier import curve, TASKS


def fake(nbytes, wins, phase="expand", **kwargs):
    return dict(dict(trial="sample", phase=phase, commit_sha="synthetic", policy_sha256="sample",
                     mode="official-fast", seed=0, trace=False, num_envs=10, num_envs_mode="official",
                     scheduled=240, reported=240, returned=240, missing=0, eval_num=20,
                     macro=wins/240, bits=dict.fromkeys(TASKS.values(), "0"*20), shared_runtime="v",
                     layout_sha256="x", jobs=dict(a=dict(status="completed")),
                     successes=wins, policy_bytes=nbytes), **kwargs)


class Curve(unittest.TestCase):
    def test_filter_and_compare(self):
        rows = list(curve([fake(1, 240, mode="dev-fast"), fake(2, 240, bits={}),
                           fake(20, 240, missing=1), fake(50, 100), fake(45, 100, "algorithmic"),
                           fake(25, 100, "formatting"), fake(37, 126), fake(37, 125, "repeat")]))
        self.assertEqual([r["pareto"] for r in rows], [False, False, False, True, True, False])
        self.assertEqual([r["algorithmic_savings"] for r in rows], ["", "", 5, "", "", ""])
        self.assertEqual([r["formatting_savings"] for r in rows], ["", "", "", 20, "", ""])

    def test_panel_drift(self):
        for change in (dict(seed=1), dict(trace=True), dict(num_envs=20),
                       dict(layout_sha256="changed"), dict(shared_runtime="other"),
                       dict(phase="formatting")):
            with self.assertRaises(ValueError):
                list(curve([fake(50, 100), fake(66, 125, **change)]))


if __name__ == "__main__":
    unittest.main()
