"""No simulator or RGB input is used to check the diagnostic receipts."""
from pathlib import Path
import json
from hashlib import sha256
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import incidents as inc

STACK = (b'PhysX error: PxGpuDynamicsMemoryConfig::collisionStackSize buffer overflow detected, '
         b'please increase its size to at least 208823616 in the scene desc! Contacts have been dropped.\n')
INVALID = b'Invalid PhysX transform detected\n'
FAULT = b'Synchronizing GPU Narrowphase failed! 700\n'


class LogAudit(unittest.TestCase):
    def setUp(self):
        self.r = dict(trial='Clean', policy_sha256='a'*64, mode='official-fast', seed=0, num_envs=10, trace=False,
                      eval_num=20, bits={inc.STORAGE:'0'*10+'-'*10})
        self.key = next(inc.inventory([self.r]))

    def test_order_and_hash(self):
        a = self.key | inc.parse(STACK+INVALID*4+FAULT+b'cudaErrorIllegalAddress')
        self.assertEqual(a['events'], ['collision_stack','invalid_pose','narrowphase_700','illegal_address'])
        self.assertEqual(a['bytes_requested'],[208823616])
        self.assertTrue(a['dropped_contacts'])
        self.assertEqual(inc.verify([a],[self.r])['stack_before_700'],1)
        b = self.key | inc.parse(FAULT+STACK)
        self.assertEqual(inc.verify([b],[self.r])['stack_before_700'],0)
        c = self.key | inc.parse(INVALID+FAULT)
        result = inc.verify([c],[self.r])
        self.assertEqual(result['invalid_before_700'],1)
        self.assertEqual(result['missing_in_700'],10)
        self.assertEqual(result['largest_request'],0)

    def test_prefix_is_not_a_fault(self):
        self.assertEqual(inc.parse(FAULT.replace(b'700',b'7000'))['events'], [])

    def test_manifest_provenance(self):
        job = dict(tasks=[inc.STORAGE],status='failed',charge_seconds=100)
        layouts = {inc.STORAGE:'c'*64}
        row = dict(self.r, shared_runtime={}, layout_sha256=layouts,commit_sha='a'*40)
        manifest = dict(seed=0,has_random_tasks=False,num_envs_mode='official',
                        num_envs=10,eval_num=20,tasks=job['tasks'], shared_runtime={},
                        policy_sha256=row['policy_sha256'],
                        layouts={inc.STORAGE:dict(count=20,prefix_sha256=layouts[inc.STORAGE])})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'manifest.json'
            path.write_text(json.dumps(manifest))
            pin = sha256(path.read_bytes()).hexdigest()
            public = dict(row,jobs={'1':dict(job,manifest_sha256=pin)})
            inc.matching(job, row, public, path)
            for bad in [dict(bits={inc.STORAGE:'1'*10+'-'*10}),dict(policy_sha256='b'*64)]:
                with self.assertRaisesRegex(ValueError,'not the study run'):
                    inc.matching(job, row, public|bad, path)
                with self.assertRaisesRegex(ValueError,'receipt mismatch'):
                    inc.verify([self.key | inc.parse(b'')],[row|bad])
            path.write_text(json.dumps(manifest)+' ')
            with self.assertRaisesRegex(ValueError,'manifest checksum'):
                inc.matching(job, row, public, path)
            path.write_text(json.dumps(manifest | dict(policy_sha256='b'*64)))
            with self.assertRaisesRegex(ValueError,'wrong manifest'):
                inc.matching(job, row, dict(row,jobs={'1':job}), path)

    def test_filters(self):
        rows = [dict(self.r,**alt) for alt in (dict(seed=1),dict(num_envs=1),
            dict(mode='dev-fast'),dict(trace=True),dict(eval_num=2))]
        self.assertEqual(list(inc.inventory(rows)),[])
        with self.assertRaises(ValueError):
            list(inc.inventory([dict(self.r,bits={'unlisted':'1'*20})]))

    def test_rejects(self):
        clean = self.key | inc.parse(b'')
        for corrupt in (dict(trial='Other'),dict(missing=1),dict(events=['invented']),
                        dict(events=['abandoned']*2),dict(log_sha256='a'),dict(bytes_requested=[1]),
                        dict(dropped_contacts=True),dict(raw='log')):
            with self.assertRaises(ValueError):
                inc.verify([clean|corrupt],[self.r])
        with self.assertRaises(ValueError):
            inc.verify([], [self.r])
