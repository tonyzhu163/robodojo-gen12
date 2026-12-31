"""Negative tests exercise the inverse independently of the outer source hash."""
import ast,copy,json,sys,unittest
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import cv2
D=Path(__file__).resolve().parent
P=D.parent/'reference/choices.py'
sys.path.insert(0,str(D.parent/'tools'))
import fixed_symbols as enums
import local_names as slots
import path_names as prefixes
import parens as punct
import lexicon
import spelling
import tight as t

@cache
def build():
    return lexicon.shorten(P.read_text())
def fresh():
    return json.loads(json.dumps(build()[1]))

def small(body,head='import cv2'):
    return head+'\ndef policy(rgb,instruction,memory):\n    '+body+'\n'

class Enums(unittest.TestCase):
    def test_actual(self):
        meta=enums.check()
        self.assertEqual(len(meta['values']),13)
        self.assertTrue(all(type(getattr(cv2,k)) is int and getattr(cv2,k)==v for k,v in enums.ENUM.items()))

    def test_duplicate_values(self):
        s=small('return 0,cv2.INTER_NEAREST,cv2.RETR_EXTERNAL,cv2.MORPH_OPEN,2,cv2.DIST_L2')
        body,m=enums.pin(s)
        self.assertEqual(len(m['sites']),4)
        self.assertIn('return 0,0,0,2,2,2',body)
        self.assertEqual(ast.dump(enums.canonical(s)),ast.dump(enums.unpin(enums.canonical(body),m)))
        altered=copy.deepcopy(m)
        altered['sites'][0][1]='RETR_EXTERNAL'
        self.assertNotEqual(ast.dump(enums.canonical(s)),ast.dump(enums.unpin(enums.canonical(body),altered)))

    def test_wrong_type_or_value(self):
        s=small('return cv2.CHAIN_APPROX_NONE')
        body,m=enums.pin(s)
        for wrong in ('True','1.0','2','-1','cv2.CHAIN_APPROX_NONE'):
            with self.subTest(wrong=wrong),self.assertRaises(ValueError):
                enums.unpin(enums.canonical(body.replace('return 1','return '+wrong)),m)
        m['runtime']['values']['CHAIN_APPROX_NONE']=True
        with self.assertRaises(ValueError):enums.unpin(enums.canonical(body),m)

    def test_lock_drift(self):
        with self.assertRaises(ValueError):enums.check(lock=D/'test_lexicon.py')

    def test_version_drift(self):
        for value in (True,2,1.0):
            cv=SimpleNamespace(__version__=enums.MODULE,**enums.ENUM)
            cv.CHAIN_APPROX_NONE=value
            with self.assertRaises(ValueError):enums.check(cv)
        cv=SimpleNamespace(__version__='4.10.0',**enums.ENUM)
        with self.assertRaises(ValueError):enums.check(cv)

    def test_import_escapes(self):
        for text in (small('return cv2.INTER_NEAREST','import cv2 as c'),small('return cv2.INTER_NEAREST','import numpy as cv2'),
                     small('cv2=rgb\n    return cv2.RETR_LIST'),small('return (lambda cv2:cv2.RETR_LIST)(rgb)'),
                     small('return [cv2.DIST_L2 for cv2 in rgb]'),small('alias=cv2\n    return alias.DIST_L2'),
                     small('cv2.DIST_L2=3\n    return cv2.DIST_L2'),small('return cv2.__dict__'),
                     small('return cv2.DIST_L2','import cv2\nimport cv2')):
            with self.subTest(text=text),self.assertRaises(ValueError):enums.pin(text)

    def test_invalid_path(self):
        body,m=enums.pin(small('return cv2.INTER_NEAREST'))
        m['sites'][0][0][0]='__dict__'
        with self.assertRaises(ValueError):enums.unpin(enums.canonical(body),m)

class FastSlots(unittest.TestCase):
    def check(self,s,m):
        f=ast.parse(s).body[0]
        new=copy.deepcopy(f)
        t.apply_names(t.identifiers(new),m)
        slots.validate(f,new,m)

    def test_dead_range_accepted(self):
        self.check('def f(x):\n a=x+1\n x=a*2\n tmp=x+4\n return tmp',{'tmp':'a'})

    def test_nested_parameter_shadow_safe(self):
        self.check('def f(x):\n def child(y):return y\n tmp=x*2\n return child(tmp)',{'tmp':'y'})

    def test_overlap_rejected(self):
        for s in ('def f(x):\n a=x\n tmp=x+1\n return a+tmp',
                  'def f(x):\n a=x\n tmp=x+1\n yield tmp\n return a',
                  'def f(x):\n a=x\n for n in x:\n  tmp=n*x\n  a+=tmp\n return a',
                  'def f(x):\n a=x\n try:\n  tmp=x\n  return tmp[0]\n except ValueError:return a'):
            with self.subTest(s=s),self.assertRaises(ValueError):self.check(s,{'tmp':'a'})

    def test_protected_names(self):
        for s,m in [('def f(x):\n tmp=x*2\n return tmp',{'tmp':'x'}),
                     ('def f(x):\n if x:tmp=2\n return tmp',{'tmp':'z'}),
                     ('def f(x):\n tmp=x*2\n return (lambda:tmp)()',{'tmp':'z'}),
                     ('def f(x):\n tmp=x*2\n return (lambda:g)()+tmp',{'tmp':'g'}),
                     ('def f(x):\n tmp=x*2\n return g(tmp)',{'tmp':'g'}),
                     ('def f(x):\n return [tmp for tmp in x]',{'tmp':'z'}),
                     ('def f(x):\n tmp=x\n return (k:=tmp)',{'tmp':'z'}),
                     ('def policy(x):\n tmp=x\n return tmp',{'tmp':'z'})]:
            with self.subTest(s=s),self.assertRaises(ValueError):self.check(s,m)

    def test_missing_site(self):
        result,m=slots.squeeze('def f(x):\n tmp=x*2\n return tmp\n')
        m['0']['sites'].pop()
        with self.assertRaises(ValueError):slots.undo(ast.parse(result),m)

class Spelling(unittest.TestCase):
    def test_prefix_tamper(self):
        plan=fresh()
        info=plan['base']
        base=ast.parse(build()[0])
        s=ast.unparse(prefixes.undo(base,info,plan['prefixes']))
        result,rows=prefixes.shorten(s,info)
        self.assertGreater(len(rows),0)
        tree=ast.parse(result);tree.body[rows[0][0]].value.value.id='bogus'
        with self.assertRaises(ValueError):prefixes.undo(tree,info,rows)

    def test_lexical_identity(self):
        s='def foo(a):\n if(x:=a):return x\n return fn(*((1,2)if a else(3,4)))\n'
        out,count=punct.shorten(s)
        self.assertEqual(count,2)
        self.assertEqual(ast.dump(ast.parse(s)),ast.dump(ast.parse(out)))

    def test_same_file(self):
        with TemporaryDirectory() as folder:
            folder=Path(folder)
            a,b,c,d=[folder/f for f in ('input','link','copy','map')]
            a.write_text("preserve")
            b.hardlink_to(a)
            c.symlink_to(a)
            for files in ([a,b],[a,c],[a,d,b],[a,d,c],[a,d,d],[d,a,b]):
                self.assertFalse(spelling.distinct(files))
            self.assertTrue(spelling.distinct([a,d]))
            self.assertEqual(a.read_text(),"preserve")

    def test_destination_created_by_output(self):
        # Simulate the output name also resolving as the map as soon as
        # it is created. Neither command may overwrite the source or result.
        from unittest.mock import patch
        from contextlib import redirect_stderr
        from io import StringIO
        for builder in (spelling,lexicon):
            with self.subTest(builder=builder),TemporaryDirectory() as folder:
                folder=Path(folder)
                source,output,sidecar=[folder/name for name in ('input','result','metadata')]
                source.write_text("source")
                original=Path.write_bytes
                def create(alias,data):
                    count=original(alias,data)
                    sidecar.hardlink_to(alias)
                    return count
                args=['compact',str(source),str(output),'--map-file',str(sidecar)]
                with patch.object(sys,'argv',args),patch.object(Path,'write_bytes',create), \
                     patch.object(builder,'shorten',return_value=('compact',{})),redirect_stderr(StringIO()), \
                     self.assertRaises(SystemExit) as stop:
                    builder.main()
                self.assertEqual(stop.exception.code,2)
                self.assertEqual(source.read_text(),'source')
                self.assertEqual(output.read_text(),'compact')

    def test_pass_order(self):
        for mode in ('L','RSP','EE',None):
            with self.assertRaises(ValueError):
                lexicon.shorten("bad source",mode)

    def test_forged_equal_value_alias(self):
        source=P.read_text()
        result=build()[0]
        plan=fresh()
        site=next(s for s in plan['enums']['sites'] if s[1]=='DIST_L2')
        site[1]='CHAIN_APPROX_SIMPLE'
        self.assertEqual(enums.ENUM['DIST_L2'],enums.ENUM[site[1]])
        with self.assertRaisesRegex(ValueError,'unrestored syntax'):lexicon.verify(source,result,plan)

    def test_wrong_storage_site(self):
        result,m=slots.squeeze('def f(x):\n tmp=x*2\n return tmp\n')
        altered=ast.parse(result)
        altered.body[0].body[0].targets[0].id='z'
        with self.assertRaisesRegex(ValueError,'slot occurrence'):slots.undo(altered,m)

    def test_roundtrip(self):
        source=P.read_text()
        result,info=build()[0],fresh()
        self.assertTrue(lexicon.verify(source,result,info))
        self.assertFalse({n.id for n in ast.walk(ast.parse(result)) if isinstance(n,ast.Name)}
                         & {'eval','exec','compile','open','__import__'})
        wrong=copy.deepcopy(info)
        wrong['enums']['sites'][0][1]='INVALID'
        with self.assertRaises(ValueError):lexicon.verify(source,result,wrong)
        with self.assertRaises(ValueError):lexicon.verify(source,result+'\n',info)
        with self.assertRaises(ValueError):lexicon.verify(source+'\n',result,info)
        self.assertGreater(len(info['slots']),0)
        self.assertEqual(info["sizes"], {"CPGB after enum substitution":55562,
                          "fast locals":55422,"path prefixes":55410,"parentheses":55410})
        self.assertEqual(lexicon.sha(result),
                         'bfb4d8a71782da067d25521ecb55a025c5fa1620b7452690b89f4429c7f7915f')


class DirectCalls(unittest.TestCase):
    def test_protected(self):
        import expressions
        for text in ('def f(x):return x+1\ndef policy(x):return f\n',
                     'def f(x):return x+1\ndef policy(x):return other(f,x)\n',
                     'def policy(x):return x+1\ndef f(x):return policy(x)\n',
                     'def f(x):return x+1\nf=other\ndef policy(x):return f(x)\n',
                     'def f(x):return x+1\ny=f(1)\ndef policy(x):return f(x)\n',
                     'def f(x):return x+1\ndef g():\n global f\n f=other\ndef policy(x):return f(x)\n',
                     'def f(x:int):return x+1\ndef policy(x):return f(x)\n',
                     '@wrap\ndef f(x):return x+1\ndef policy(x):return f(x)\n',
                     'def f(x):return (yield x)\ndef policy(x):return f(x)\n'):
            with self.subTest(text=text):
                self.assertEqual(expressions.shorten(text),(text,[]))

    def test_roundtrip_and_forgery(self):
        import expressions
        src='def f(x,y=3):return x*y,x-y\ndef policy(x):return f(x)\n'
        output,table = expressions.shorten(src)
        self.assertLess(len(output),len(src))
        self.assertEqual(ast.dump(ast.parse(src)),ast.dump(expressions.undo(ast.parse(output), table)))
        for invalid in (table*2,[[-2,'f']],[[0,'g']],[[1,'policy']]):
            with self.assertRaises(ValueError):
                expressions.undo(ast.parse(output),invalid)
        with self.assertRaisesRegex(ValueError,'escaping helper'):
            expressions.undo(ast.parse(output.replace('return f(x)','return f')),table)

    def test_optional_built_program(self):
        src=P.read_text()
        base,_=build()
        emitted,meta=lexicon.shorten(src,lexicon.EXPRESSIONS)
        self.assertLess(len(emitted),len(base))
        self.assertGreater(len(meta['expressions']),10)
        self.assertFalse(any(k=='policy' for _,k in meta['expressions']))
        saved=json.loads(json.dumps(meta))
        self.assertTrue(lexicon.verify(src,emitted,saved))
        saved['expressions'].pop()
        with self.assertRaises(ValueError):
            lexicon.restore(emitted,saved)

if __name__=='__main__':
    unittest.main()
