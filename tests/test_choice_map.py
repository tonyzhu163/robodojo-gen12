from pathlib import Path
import json
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
import choice_map as cm


class Page(unittest.TestCase):
    def test_local(self):
        page = cm.render(root)
        self.assertEqual(page.encode(),(root/'docs/primitives.html').read_bytes())
        for forbidden in ('https://','http://','fetch(','<script src','@payload@','innerHTML'):
            self.assertNotIn(forbidden,page)
        data = json.loads(page.split('const data=',1)[1].split(';\n',1)[0])
        self.assertEqual(len(set(data['tasks'])),12)
        by_name = {row['name']:row['counts'] for row in data['samples']}
        self.assertEqual(len(by_name),8)
        def counts(name):
            return tuple(map(sum,zip(*by_name[name],strict=True)))
        self.assertEqual(counts('Placement'),(82,98,7))
        self.assertEqual(counts('Motion'),(480,511,192))
        self.assertEqual(counts('Control'),(0,511,0))
        self.assertEqual(by_name['Overlap'][data['tasks'].index('Stack blocks')][2],2)
        self.assertEqual(by_name['Placement'][data['tasks'].index('Stack bowls')],[1,1,4])


if __name__=='__main__':
    unittest.main()
