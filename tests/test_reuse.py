"""Rebuild and check the standalone function browser against measured source spans."""
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import reuse


class Reuse(unittest.TestCase):
    def test_render(self):
        html = reuse.render(root)
        self.assertEqual(html + '\n', (root/'docs/reuse.html').read_text(encoding='utf-8'))
        data = json.loads(html.split('id="data">', 1)[1].split('</script>', 1)[0])
        self.assertEqual(data['tasks'], list(reuse.TASKS.values()))
        self.assertEqual(len(data['labels']), len(data['tasks']))
        self.assertEqual([item['label'] for item in data['stages']], ['Expanded', 'Consolidated'])
        for stage in data['stages']:
            self.assertEqual(sum(f['bytes'] for f in stage['functions']) + stage['module'], stage['bytes'])
            self.assertTrue(all(f['source'].lstrip().startswith('def ') for f in stage['functions']))
            self.assertEqual({i for f in stage['functions'] for i in f['tasks']}, set(range(12)))
        remote = []
        class Audit(HTMLParser):
            def handle_starttag(self, tag, attrs):
                remote.extend((tag, k) for k, _ in attrs if k in ('src', 'href', 'srcset', 'action'))
        Audit().feed(html)
        self.assertFalse(remote)
        self.assertNotIn('fetch(', reuse.SCRIPT)

    def test_corruption(self):
        pair = json.loads((root/'docs/sharing.json').read_bytes())
        expanded = (root/'reference/expanded.py').read_bytes()
        with self.assertRaises(ValueError):
            reuse.describe('expanded', expanded + b' ', pair[0])
        pair[0]['functions'][0]['bytes'] += 1
        with self.assertRaises(ValueError):
            reuse.describe('expanded', expanded, pair[0])


if __name__ == '__main__':
    unittest.main()
