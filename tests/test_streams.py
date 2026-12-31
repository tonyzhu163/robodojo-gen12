"""Replay private clean RGB through the installed Python adapters, without physics.

Run tests/test_streams.py RUNS for the initial compact or tools/checkpoint.py
RUNS to verify the current checkpoint. One policy serves all asynchronous queues.
"""
from contextlib import contextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'tools'), str(root/'official')]
import corpus
import replay
import tight
from replay import require


@contextmanager
def server(initial=None):
    # The lab's simulator, serialization and state converter are absent on CPU.
    # Keep row order and values, and use the actual Model, deploy and policy.
    def unpack(row, kind, dims):
        require(kind == 'joint' and dims == 14 and row.shape == (14,), 'bad output')
        return row.tolist()

    stubs = {
        'XPolicyLab.model_template': SimpleNamespace(ModelTemplate=object),
        'XPolicyLab.utils.process_data': SimpleNamespace(
            get_robot_action_dim_info=lambda config: 14, unpack_robot_state=unpack),
        'XPolicyLab.utils.action_chunks': SimpleNamespace(
            validate_action_chunk=lambda chunk, env: None),
    }
    with patch.dict(sys.modules, stubs):
        from RGBCode import deploy, model
    binding = nullcontext()
    if initial is not None:
        namespace = {}
        exec(compile(initial, '<initial compact>', 'exec'), namespace)
        binding = patch.object(model, 'policy', namespace['policy'])
    threads = cv2.getNumThreads()
    # Model.reset() reads the variable again at every batch boundary.
    try:
        with binding, patch.dict(os.environ, {'RGB_TRACE': ''}):
            yield deploy.evaluate, model.Model({'action_type': 'joint'})
    finally:
        cv2.setNumThreads(threads)


class Batch:
    num_envs = 10

    def __init__(self, model, entries):
        self.model = model
        self.model.reset()
        self.indices = [8, 1, 7, 4, 9, 0, 6, 5, 3, 2][:len(entries)]
        self.end_flag = [False]*self.num_envs
        self.tracks = {
            i: SimpleNamespace(folder=folder, calls=calls, count=0, rows=0, pending=0,
                               ended=False, stream=sha256(), index=index)
            for i, (index, folder, calls) in zip(self.indices, entries, strict=True)
        }

    def get_running_env_idx_list(self):
        return self.indices

    def get_obs_batch(self, env_idx_list):
        self.requests = list(env_idx_list)
        batch = []
        for i in self.requests:
            t = self.tracks[i]
            require(t.pending == 0 and not t.ended, 'wrong observation boundary')
            r = t.calls[t.count]
            image = replay.frame(t.folder, r)
            batch.append(dict(vision={'cam_head': {'color': image}}, instruction=r['instruction']))
            t.count += 1
        return batch

    def call(self, method, obs):
        require(method == 'decide', method)
        replies = self.model.decide(obs)
        for i, reply in zip(self.requests, replies, strict=True):
            t = self.tracks[i]
            t.pending, t.ended = len(reply['actions']), reply['end']
            require(t.ended == (t.pending == 0), 'unexpected termination')
            t.stream.update(struct.pack('<Q?', t.pending, t.ended))
        return replies

    def take_action_batch(self, actions, env_idx_list):
        for i, row in zip(env_idx_list, actions, strict=True):
            t = self.tracks[i]
            require(t.pending > 0 and not self.end_flag[i], 'misrouted command')
            t.stream.update(replay.commands([row], None))
            t.rows += 1
            t.pending -= 1
            # Input is exhausted. This need not be the policy's last decision.
            self.end_flag[i] = t.count == len(t.calls) and not t.pending

    def finish(self, results):
        for i, t in self.tracks.items():
            require(t.pending == 0 and (t.ended or self.end_flag[i]), 'truncated queue')
            results[t.index] = dict(sha256=t.stream.hexdigest(), calls=t.count,
                                    ended=t.ended, rows=t.rows)


def join(results, baseline):
    require(len(results) == len(baseline) and results, 'different inventory')
    h = sha256()
    for item, ref in zip(results, baseline, strict=True):
        require(item and all(item[k] == ref['b'][k] for k in ('sha256', 'calls', 'rows', 'ended')),
                'a delivered stream differed from isolated replay')
        h.update(bytes.fromhex(item['sha256']))
    return h.hexdigest()


def run(archive, proof=None):
    initial = None
    if proof is None:
        # Preserve the original replay command and its archived result.
        freeze = (root/'reference/initial-freeze.json').read_bytes()
        proof = replay.parse(replay.regular(archive/'comparisons/formatting.json'))
        initial = tight.shorten((root/'reference/consolidated.py').read_text(encoding='utf-8'))[0]
        policy = sha256(initial.encode()).hexdigest()
    else:
        freeze = (root/'official/freeze.json').read_bytes()
        policy = sha256((root/'official/RGBCode/policy.py').read_bytes()).hexdigest()
    files = json.loads(freeze)['files']
    for name in ('model.py', 'deploy.py'):
        require(sha256((root/'official/RGBCode'/name).read_bytes()).hexdigest()
                == files[name], 'different adapter')
    require(policy == files['policy.py'] == proof['policy_sha256'][1],
            'different policy')
    partial = ['gen12-obs-p1', 'g12c-relay-b', 'g12c-tools-d']
    items, inventory = [], {}
    for name, digest, entries in corpus.inputs(archive, partial, ['g12c-plunge-a']):
        inventory[name] = dict(trace_sha256=digest, partial=name in partial, episodes=len(entries))
        for label, folder, calls, _ in entries:
            k = len(items)
            require(proof['episodes'][k]['episode'] == name + label[1:], 'reordered inputs')
            items.append((k, folder, calls))
    require(len(items) == proof['total'], 'recording count changed')
    raw = json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()
    require(sha256(raw).hexdigest() == proof['corpus_sha256'] and inventory == proof['archive'],
            'archive changed')
    results = [None]*len(items)
    # Deal the ordered recordings across batches to mix tasks and queue lengths.
    batches = (len(items)+Batch.num_envs-1)//Batch.num_envs
    with server(initial) as (evaluate, client):
        for i in range(batches):
            env = Batch(client, items[i::batches])
            evaluate(env, env)
            env.finish(results)
    return dict(
        batches=batches, capacity=Batch.num_envs, recordings=len(items),
        corpus_sha256=proof['corpus_sha256'], policy_sha256=policy,
        freeze_sha256=sha256(freeze).hexdigest(),
        command_sha256=join(results, proof['episodes']),
        calls=sum(t['calls'] for t in results), rows=sum(t['rows'] for t in results),
        ended=sum(t['ended'] for t in results),
    )


class Streams(unittest.TestCase):
    def test_ambient_recording_disabled_on_every_reset(self):
        threads = cv2.getNumThreads()
        with patch.dict(os.environ, {'RGB_TRACE': 'would-write'}):
            with server() as (_, client):
                self.assertFalse(client.record)
                for _ in range(3):
                    Batch(client, [])
                    self.assertFalse(client.record)
            self.assertEqual(os.environ['RGB_TRACE'], 'would-write')
        self.assertEqual(cv2.getNumThreads(), threads)

    def test_check_all_boundaries(self):
        a = dict(sha256='1'*64, rows=14, calls=2, ended=True)
        b = dict(a, sha256='2'*64)
        base = [dict(b=a), dict(b=b)]
        self.assertEqual(join([a, b], base), sha256(bytes.fromhex('1'*64+'2'*64)).hexdigest())
        for bad in [[a], [b, a], [dict(a, rows=13), b], [a, dict(b, calls=3)], [dict(a, ended=False), b]]:
            with self.assertRaises(ValueError):
                join(bad, base)

    def test_pins(self):
        summary = json.loads((root/'docs/interleave.json').read_bytes())
        pin = (root/'reference/initial-freeze.json').read_bytes()
        pairs = json.loads((root/'docs/parity.json').read_bytes())
        policy = json.loads(pin)['files']['policy.py']
        p, = [x for x in pairs if x['policy_sha256'][1] == policy]
        self.check_summary(summary, pin, p)

    def test_current_pins(self):
        checkpoint = json.loads((root/'docs/checkpoint.json').read_bytes())
        summary, p = checkpoint['interleave'], checkpoint['parity']
        initial = json.loads((root/'docs/interleave.json').read_bytes())
        self.assertEqual(summary['corpus_sha256'], initial['corpus_sha256'])
        self.assertEqual(summary['recordings'], initial['recordings'])
        self.assertRegex(checkpoint['comparison_sha256'], '^[0-9a-f]{64}$')
        self.assertFalse(Path(checkpoint['comparison']).is_absolute())
        self.assertNotIn('..', Path(checkpoint['comparison']).parts)
        self.check_summary(summary, (root/'official/freeze.json').read_bytes(), p)

    def check_summary(self, summary, pin, p):
        self.assertEqual(summary['freeze_sha256'], sha256(pin).hexdigest())
        policy = json.loads(pin)['files']['policy.py']
        self.assertEqual(summary['policy_sha256'], policy)
        self.assertEqual(p['policy_sha256'][1], policy)
        self.assertEqual(p['different'], 0)
        self.assertEqual(p['rows'][0], p['rows'][1])
        self.assertEqual(p['command_sha256'][0], p['command_sha256'][1])
        self.assertEqual(summary['capacity'], 10)
        self.assertEqual(summary['batches'], (p['total']+9)//10)
        self.assertEqual(summary['recordings'], p['total'])
        self.assertEqual(summary['calls'], p['compared_calls'])
        self.assertEqual(summary['corpus_sha256'], p['corpus_sha256'])
        self.assertEqual(summary['rows'], p['rows'][1])
        self.assertEqual(summary['command_sha256'], p['command_sha256'][1])


if __name__ == '__main__':
    if len(sys.argv) == 2 and not sys.argv[1].startswith('-'):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2))
    else:
        unittest.main()
