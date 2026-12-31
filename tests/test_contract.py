"""Exercise official transport and packaging without importing a controller or simulator."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np


OFFICIAL = Path(__file__).resolve().parents[1] / "official"


def adapter(name):
    spec = importlib.util.spec_from_file_location(
        f"_contract.{name}", OFFICIAL / "RGBCode" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.policy = Mock()
        self.validate = Mock()

        def unpack(row, kind, dims):
            self.assertEqual((kind, dims, row.shape), ("joint", 14, (14,)))
            return row.tolist()

        stubs = {
            "_contract.policy": SimpleNamespace(policy=self.policy),
            "XPolicyLab.model_template": SimpleNamespace(ModelTemplate=object),
            "XPolicyLab.utils.process_data": SimpleNamespace(
                get_robot_action_dim_info=lambda config: 14, unpack_robot_state=unpack),
            "XPolicyLab.utils.action_chunks": SimpleNamespace(validate_action_chunk=self.validate),
            "cv2": SimpleNamespace(setNumThreads=Mock()),
        }
        with patch.dict(sys.modules, stubs):
            self.deploy = adapter("deploy")
            model = adapter("model")
        # Keep the caller's tracing configuration and OpenCV thread count untouched.
        model.os = SimpleNamespace(environ={})
        self.model = model.Model({"action_type": "joint"})

    def test_sparse_lanes_and_unequal_queues(self):
        images = [np.zeros((480, 640, 3), np.uint8) for _ in range(5)]
        text = "An instruction shared by every lane"
        memories = [object() for _ in range(3)]
        rows = [list(range(i, i + 14)) for i in range(7)]
        self.policy.side_effect = [
            (rows[:1], memories[0]), (rows[1:4], memories[1]), (rows[4:6], memories[2]),
            ([], None), (rows[6:], None),
        ]
        received, steps = [], []

        def observe(env_idx_list):
            batch = []
            for _ in env_idx_list:
                rgb = images[len(received)]
                received.append(rgb)
                batch.append(dict(vision={"cam_head": {"color": rgb, "depth": object()},
                                          "other": object()},
                                  instruction=text, state=object(), metadata=object()))
            return batch

        def step(actions, env_idx_list):
            steps.append((env_idx_list.copy(), actions))
            env.end_flag[3] = True  # Stop lane 3 with a row still queued.

        def call(method, obs):
            self.assertEqual(method, "decide")
            self.assertEqual(len(obs), 4)
            return self.model.decide(obs)

        env = SimpleNamespace(num_envs=4, end_flag=[False]*4,
                              get_running_env_idx_list=lambda: [0, 2, 3],
                              get_obs_batch=observe, take_action_batch=step)
        self.deploy.eval_one_episode_batch(env, SimpleNamespace(call=call))
        self.assertEqual(steps, [
            ([0, 2, 3], [rows[0], rows[1], rows[4]]),
            ([2], [rows[2]]), ([2], [rows[3]]), ([2], [rows[6]])])
        self.assertEqual(self.validate.call_count, 4)
        expected = [None, None, None, memories[0], memories[1]]
        for call, image, memory in zip(self.policy.call_args_list, images, expected, strict=True):
            self.assertFalse(call.kwargs)
            rgb, instruction, state = call.args
            self.assertIs(rgb, image)
            self.assertFalse(rgb.flags.writeable)
            self.assertEqual(instruction, text)
            self.assertIs(state, memory)

    def test_every_sparse_lane_order(self):
        from itertools import permutations

        photos = [np.zeros((480, 640, 3), np.uint8) for _ in range(5)]
        def respond(rgb, text, memory):
            self.assertIsNone(memory)
            self.assertEqual(text, "Same text")
            index = next(i for i, frame in enumerate(photos) if rgb is frame)
            return [[float(index)]*14 for _ in range(1 + index//2)], None

        def observe(env_idx_list):
            return [dict(vision={"cam_head": {"color": photos[i]}}, instruction="Same text")
                    for i in env_idx_list]

        self.policy.side_effect = respond
        client = SimpleNamespace(call=lambda method, obs: self.model.decide(obs))
        for order in permutations((0, 2, 4)):
            with self.subTest(order=order):
                self.model.reset()
                received = {0: [], 2: [], 4: []}
                def step(actions, env_idx_list):
                    for lane, row in zip(env_idx_list, actions, strict=True):
                        received[lane].append(row)
                env = SimpleNamespace(num_envs=5, end_flag=[False]*5,
                                      get_running_env_idx_list=lambda: list(order),
                                      get_obs_batch=observe, take_action_batch=step)
                self.deploy.eval_one_episode_batch(env, client)
                self.assertEqual(received, {i: [[float(i)]*14]*(1+i//2) for i in received})

    def test_reset_clears_finished_and_live_lanes(self):
        obs = dict(rgb=np.zeros((480, 640, 3), np.uint8), instruction="test")
        self.policy.side_effect = [([], None), ([[0]*14], object()), ([], None), ([], None)]
        replies = self.model.decide([obs, obs])
        self.assertEqual([reply["end"] for reply in replies], [True, False])
        with self.assertRaisesRegex(ValueError, "reset"):
            self.model.decide([obs])
        self.model.reset()
        self.assertEqual(self.model.decide([obs, obs]), [{"actions": [], "end": True}]*2)
        self.assertEqual([call.args[2] for call in self.policy.call_args_list], [None]*4)

    def test_rejects_extra_inputs_and_empty_progress(self):
        obs = dict(rgb=np.zeros((480, 640, 3), np.uint8), instruction="test")
        with self.assertRaises(ValueError):
            self.model.decide([dict(obs, depth=object())])
        self.policy.assert_not_called()
        self.policy.return_value = [], object()
        with self.assertRaisesRegex(ValueError, "progress"):
            self.model.decide([obs])


class PackagingTest(unittest.TestCase):
    def test_frozen_install_and_refusal_to_replace(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "scripts/robodojo.sh").touch()
            (root / "XPolicyLab/policy").mkdir(parents=True)
            (root / "XPolicyLab/model_template.py").touch()
            dest = root / "XPolicyLab/policy/RGBCode"

            def run(*args, error=None):
                result = subprocess.run([sys.executable, "-E", "-s", "-B", *args],
                                        cwd=root, capture_output=True, text=True)
                if error is None:
                    self.assertEqual(result.returncode, 0, result.stderr)
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(error, result.stderr)

            package = OFFICIAL / "package_policy.py"
            run(package, "--check")
            run(package, "--dojo", root)
            pin = json.loads((OFFICIAL / "freeze.json").read_bytes())
            self.assertEqual(json.loads((dest / "freeze.json").read_bytes()), pin)
            self.assertEqual((dest / "policy.py").stat().st_size, pin["policy_bytes"])
            for name, digest in pin["files"].items():
                self.assertEqual(hashlib.sha256((dest / name).read_bytes()).hexdigest(), digest)
            verify = dest / "verify.py"
            run(verify, pin["checkpoint"])
            run(verify, "wrong-checkpoint", error="mismatch")
            # Damage only the disposable install. Keep the byte count unchanged.
            deploy = dest / "deploy.yml"
            damaged = bytearray(deploy.read_bytes())
            damaged[0] ^= 1
            deploy.write_bytes(damaged)
            run(verify, pin["checkpoint"], error="mismatch")
            run(package, "--dojo", root, error="refusing to overwrite")
            self.assertEqual(deploy.read_bytes(), damaged)


if __name__ == "__main__":
    unittest.main()
