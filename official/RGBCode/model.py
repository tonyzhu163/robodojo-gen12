"""Isolated XPolicyLab policy process. Only the two allowed inputs reach policy()."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import mkdtemp

import cv2
import numpy as np

from XPolicyLab.model_template import ModelTemplate
from XPolicyLab.utils.process_data import get_robot_action_dim_info, unpack_robot_state
from .policy import policy


class Model(ModelTemplate):
    def __init__(self, model_cfg):
        super().__init__()
        if model_cfg.get("action_type", "joint") != "joint":
            raise ValueError("RGBCode supports joint targets only")
        self.dims = get_robot_action_dim_info(model_cfg.get("env_cfg_type", "arx_x5"))
        cv2.setNumThreads(1)
        self.reset()

    def reset(self):
        self.observations = {}
        self.memory = {}
        self.done = set()
        self.logs = {}
        self.record = os.environ.get("RGB_TRACE")

    def log(self, lane, rgb, instruction, commands, end):
        """Write-only practice diagnostics, outside the policy."""
        if lane not in self.logs:
            self.logs[lane] = (Path(mkdtemp(dir=self.record, prefix=f"{lane}-")), 0)
        folder, call = self.logs[lane]
        name = f"{call:04}.png"
        if not cv2.imwrite(str(folder / name), rgb[:, :, ::-1]):
            raise OSError("RGB capture failed")
        q = np.ascontiguousarray(commands, dtype="<f8").reshape(-1, 2, 7)
        record = dict(rgb=name, instruction=instruction, length=len(q), end=end,
                      commands=sha256(q.tobytes()).hexdigest(), image=sha256(rgb.tobytes()).hexdigest())
        with (folder / "records.jsonl").open("a") as f:
            print(json.dumps(record, sort_keys=True), file=f)
        self.logs[lane] = (folder, call+1)


    def update_obs(self, obs):
        self.update_obs_batch([obs])

    def update_obs_batch(self, obs_list):
        self.observations = {}
        for lane, obs in enumerate(obs_list):
            if obs is None:
                continue
            if set(obs) != {"rgb", "instruction"}:
                raise ValueError("only RGB and the short instruction are allowed")
            rgb, instruction = obs["rgb"], obs["instruction"]
            if (not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or
                    rgb.shape != (480, 640, 3) or type(instruction) is not str):
                raise ValueError("invalid observation")
            rgb.flags.writeable = False
            self.observations[lane] = (rgb, instruction)

    def get_action(self):
        return self.get_action_batch([0])[0]

    def get_action_batch(self, env_idx_list=None):
        lanes = list(self.observations) if env_idx_list is None else env_idx_list
        chunks = []
        for lane in lanes:
            if lane in self.done:
                raise ValueError("episode has ended, reset required")
            rgb, instruction = self.observations.pop(lane)
            q, mem = policy(rgb, instruction, self.memory.get(lane))
            if self.record:
                self.log(lane, rgb, instruction, q, mem is None)
            if mem is None:
                self.done.add(lane)
            elif not len(q):
                raise ValueError("a continuing policy must make progress")
            self.memory[lane] = mem
            actions = []
            for pair in q:
                flat = np.asarray(pair, dtype=np.float64).ravel()
                if not np.isfinite(flat).all():
                    raise ValueError("non-finite joint command")
                actions.append(unpack_robot_state(flat, "joint", self.dims))
            chunks.append(actions)
        return chunks

    def decide(self, obs):
        """Explicit terminal messages permit asynchronous action chunk lengths."""
        self.update_obs_batch(obs)
        lanes = list(self.observations)
        actions = self.get_action_batch(lanes)
        return [{"actions": q, "end": lane in self.done}
                for lane, q in zip(lanes, actions, strict=True)]
