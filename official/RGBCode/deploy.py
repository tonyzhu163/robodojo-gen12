"""Run joint targets from separate policy streams on the simulator side."""
from collections import deque

import numpy as np
from XPolicyLab.utils.action_chunks import validate_action_chunk


def inputs(obs):
    rgb = np.ascontiguousarray(obs["vision"]["cam_head"]["color"])
    return {"rgb": rgb, "instruction": obs["instruction"]}


def evaluate(env, client):
    # The server enumerates nonempty slots in increasing order. Keep each
    # observation, reply and queue aligned even for an unordered active set.
    lanes = sorted(env.get_running_env_idx_list())
    pending = {i: deque() for i in lanes}
    finished = set()
    while lanes:
        needed = [i for i in lanes if not pending[i] and i not in finished]
        if needed:
            frames = [None] * env.num_envs
            for lane, obs in zip(needed, env.get_obs_batch(env_idx_list=needed), strict=True):
                frames[lane] = inputs(obs)
            replies = client.call("decide", obs=frames)
            for i, reply in zip(needed, replies, strict=True):
                if type(reply.get("end")) is not bool:
                    raise ValueError("missing end marker")
                if reply["end"]:
                    finished.add(i)
                chunk = reply["actions"]
                if not isinstance(chunk, list) or not chunk and i not in finished:
                    raise ValueError("empty nonterminal response")
                if chunk:
                    validate_action_chunk(chunk, env)
                    pending[i].extend(chunk)
        active = [i for i in lanes if pending[i]]
        if not active:
            break
        env.take_action_batch([pending[i].popleft() for i in active], env_idx_list=active)
        lanes = [i for i in active if not env.end_flag[i]]


def eval_one_episode(TASK_ENV, model_client):
    evaluate(TASK_ENV, model_client)


def eval_one_episode_batch(TASK_ENV, model_client):
    evaluate(TASK_ENV, model_client)
