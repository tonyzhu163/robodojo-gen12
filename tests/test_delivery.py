"""Check the standalone edition without simulator access or private recordings."""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import subprocess
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import choice_map
import feedback
import panel
import scorecard
import study


def digest(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()


def proof(name):
    return json.loads((ROOT / 'docs' / (name + '.json')).read_bytes())


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        self.paths += [v for k, v in attrs if k in ('src', 'href') and v]


class Delivery(unittest.TestCase):
    def test_contents(self):
        listed = {}
        for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
            h, name = line.split('  ', 1)
            self.assertRegex(h, '^[0-9a-f]{64}$')
            self.assertNotIn(name, listed)
            path = ROOT / name
            self.assertTrue(path.resolve().is_relative_to(ROOT))
            self.assertEqual(path.resolve().relative_to(ROOT).as_posix(), name)
            self.assertNotEqual(name, 'SHA256SUMS')
            self.assertTrue(path.is_file())
            self.assertEqual(digest(name), h, name)
            listed[name] = h
        self.assertEqual(list(listed), sorted(listed))
        for path in ['README.md', 'TASK.md', 'official/freeze.json', 'reference/final.py',
                     'official/RGBCode/policy.py', 'tests/test_delivery.py', 'docs/scorecard.md']:
            self.assertIn(path, listed)
        for name in listed:
            src = ROOT / name
            if name.endswith('.md'):
                links = re.findall(r'\]\(([^)]+)\)', src.read_text())
            elif name.endswith('.html'):
                parser = Assets()
                parser.feed(src.read_text())
                links = parser.paths
            else:
                continue
            for link in links:
                dest = urlsplit(link)
                if dest.scheme == 'https' and name.endswith('.md'):
                    continue
                self.assertFalse(dest.scheme or dest.netloc, (name, link))
                if dest.path:
                    local = (src.parent / unquote(dest.path)).resolve().relative_to(ROOT)
                    if local.as_posix() != 'SHA256SUMS':
                        self.assertIn(local.as_posix(), listed, (name, link))

    def test_documented_commands(self):
        guide = (ROOT / 'docs/compute.md').read_text()
        for path in [ROOT/'README.md', ROOT/'docs/compute.md']:
            text = path.read_text()
            self.assertNotIn('undefined', text)
            self.assertNotIn('[object Object]', text)
            blocks = re.findall(r'^`{3}sh\n(.*?)^`{3}$', text, re.S | re.M)
            self.assertTrue(blocks)
            for block in blocks:
                self.assertTrue(block.strip().startswith(('uv ', 'unset ', 'work=', 'out=')))
                subprocess.run(['bash','-n'],input=block,text=True,check=True)
                for body in re.findall(r"<<'PY'\n(.*?)^PY$", block, re.S | re.M):
                    compile(body,str(path),'exec')
        section = guide.split('### Repeat both compression comparisons from RGB\n',1)[1].split('\n###',1)[0]
        for snippet in ('corpus.compare(', 'first_plan.compare(', 'report.comparison(',
                        "'W02'", "'W03'", 'actual == saved'):
            self.assertIn(snippet,section)

    def test_rebuild_reports(self):
        data = proof('study')
        panels = study.verify(data)
        for name, content in [('scorecard.md', scorecard.build()),
                              ('practice.html', panel.render(panels, data['frontier'])),
                              ('primitives.html', choice_map.render(ROOT))]:
            self.assertEqual((ROOT / 'docs' / name).read_bytes(), content.encode(), name)

    def test_cross_checks(self):
        ck, actions = proof('checkpoint'), proof('decisions')['w03']
        scoped, wire = proof('choice-scope'), proof('wire')
        inter = ck['interleave']
        source, package = digest('reference/final.py'), digest('official/RGBCode/policy.py')
        pin = digest('official/freeze.json')
        self.assertEqual(ck['source'], 'reference/final.py')
        self.assertEqual(source, scoped['source'])
        self.assertEqual(source, actions['raw_sha256'])
        self.assertEqual(package, actions['compact_sha256'])
        self.assertEqual(package, inter['policy_sha256'])
        self.assertEqual(package, wire['policy'])
        self.assertEqual(pin, wire['freeze'])
        self.assertEqual(pin, inter['freeze_sha256'])
        self.assertEqual(ck['policy_bytes'], actions['compact'])
        self.assertEqual(ck['source_bytes'], actions['readable'])
        comparisons = proof('study')['checks']['W03']
        core, opening = comparisons['core'], comparisons['opening']
        self.assertEqual(ck['parity'], {k:v for k,v in core.items() if k != 'per_task'})
        self.assertEqual([source, package], core['policy_sha256'])
        views = proof('feedback')
        feedback.verify(views,(ROOT/'reference/final.py').read_bytes())
        self.assertEqual((views['source'],views['policy'],views['stream'],views['corpus']),
                         (source,package,inter['command_sha256'],core['corpus_sha256']))
        self.assertIn(feedback.table(views['per_task']), (ROOT/'docs/choices.md').read_text())
        for name, r in views['per_task'].items():
            event = actions['per_task'][name]
            self.assertEqual((r['histories'], r['calls'], r['rows']),
                             (event['episodes'], event['calls'], event['rows']))
        self.assertEqual(core['corpus_sha256'], actions['corpus_sha256'])
        self.assertEqual(core['corpus_sha256'], scoped['corpus'])
        self.assertEqual(core['corpus_sha256'], inter['corpus_sha256'])
        for stamp in [actions['command_sha256'], scoped['stream'], inter['command_sha256']]:
            self.assertEqual(core['command_sha256'], [stamp, stamp])
        self.assertEqual((inter['recordings'], inter['calls'], inter['rows']),
                         (core['total'], core['compared_calls'], core['rows'][0]))
        self.assertEqual(wire['corpus'], scoped['opening']['corpus'])
        self.assertEqual(wire['output'], scoped['opening']['stream'])
        self.assertEqual(wire['corpus'], opening['corpus_sha256'])
        self.assertEqual((wire['views'], wire['calls'], wire['rows']),
                         (opening['frames'], opening['compared_calls'], opening['rows'][0]))


if __name__ == '__main__':
    unittest.main()
