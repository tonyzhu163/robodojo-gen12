"""Python 3.12. Run tests/test_sharing.py [runs full05-report.json].

With arguments, independently replay the ordered archive without monitoring
and check the report against the readable full05 artifact.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
try:
    import sharing
finally:
    sys.path.pop(0)


class EntryTest(unittest.TestCase):
    def test_methods_nested_code_and_generators(self):
        outer = 'def outer():\n    def nested(): return "é"\n    return nested()\n'.encode()
        method = b'    @staticmethod\n    def consume(): return outer()\n'
        stream = b'def stream():\n    yield 1\n    yield 2\n'
        unread = b'def unread(): yield outer()\n'
        source = outer + b'\nclass Box:\n' + method + stream + unread
        code = compile(source, '<fixture>', 'exec')
        functions = list(sharing.definitions(source, code))
        hits = {id(fn): set() for fn, _ in functions}
        namespace = {}
        with sharing.monitor(functions) as seen:
            exec(code, namespace)
            namespace['unread']()
            iterator = namespace['stream']()
            self.assertFalse(seen)
            next(iterator)
            namespace['Box'].consume()
            for key in seen:
                hits[key].add('one')
            seen.clear()
            next(iterator)
            namespace['outer']()
            for key in seen:
                hits[key].add('two')
        result = sharing.summarize(functions, hits, len(source))
        self.assertEqual([(f['name'], f['bytes'], f['tasks']) for f in result['functions']], [
            ('outer', len(outer), ['one', 'two']), ('Box.consume', len(method), ['one']),
            ('stream', len(stream), ['one']), ('unread', len(unread), [])])
        self.assertEqual(result['module_bytes'], len(b'\nclass Box:\n'))
        self.assertEqual(result['groups']['multi_task'], dict(functions=1, bytes=len(outer)))

    def test_cleanup_after_failure(self):
        api = sys.monitoring
        slots = [api.get_tool(i) for i in range(6)]
        source = b'def a(): pass'
        functions = list(sharing.definitions(source, compile(source, '<fixture>', 'exec')))
        with self.assertRaises(RuntimeError):
            with sharing.monitor(functions):
                raise RuntimeError()
        self.assertEqual(slots, [api.get_tool(i) for i in range(6)])


def verify(root, report):
    replay = sharing.replay
    source = replay.regular(root / 'artifacts/full05/policy.py')
    code = compile(source, '<policy>', 'exec')
    partial = ('gen12-obs-p1', 'g12c-relay-b', 'g12c-tools-d')
    empty = ('g12c-plunge-a',)
    expected = '75d4a12e1e66856f0b1def8deb2adeaec751378ac4d2a4c01eb39faa6cee24a3'
    signature, recordings = sharing.inventory(root, partial, empty, expected)
    assert len(recordings) == 511
    commands = sha256()
    tasks = {name: Counter() for name in replay.CLEAN}
    for task, folder, calls in recordings:
        frames = [replay.frame(folder, row) for row in calls]
        blocks, info = replay.run(code, frames, calls)
        commands.update(bytes.fromhex(info['sha256']))
        tasks[task].update(total=1, frames=len(calls), calls=len(blocks), rows=info['rows'],
                           complete=int(calls[-1]['end'] and info['ended'] and len(blocks) == len(calls)))
    raw = replay.regular(report)
    data = json.loads(raw)
    assert str(root.resolve()).encode() not in raw
    assert data['policy_sha256'] == sha256(source).hexdigest()
    assert data['command_sha256'] == commands.hexdigest() and data['corpus_sha256'] == signature
    assert data['per_task'] == tasks
    for key, value in sum(tasks.values(), Counter()).items():
        assert data[key] == value
    assert data['policy_bytes'] == len(source) == data['module_bytes'] + sum(
        group['bytes'] for group in data['groups'].values())
    by_name = {fn['name']: set(fn['tasks']) for fn in data['functions']}
    assert by_name['policy'] == by_name['Motion.park'] == replay.CLEAN
    assert by_name['sweep'] == {'sweep_blocks'}
    print('verified', len(recordings), 'recordings', commands.hexdigest())


if __name__ == '__main__':
    if len(sys.argv) == 3 and not sys.argv[1].startswith('-'):
        sharing.cv2.setNumThreads(1)
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
        sys.argv[1:] = []
    unittest.main()
