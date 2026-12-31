"""Reversible source spelling and liveness checks for the offline build."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import spelling
import tight

def check_inverse(source,out,info):
    tree=tight.prepared(ast.parse(tight.lexical.strip_docs(source)))
    rebuilt=spelling.restore(out,json.loads(json.dumps(info)))
    if ast.dump(tree)!=ast.dump(rebuilt):
        raise AssertionError('offline map failed round trip')
    def bits(t):
        return [struct.pack('>d',n.value) for n in ast.walk(t)
                if isinstance(n,ast.Constant) and type(n.value)==float]
    assert bits(tree)==bits(rebuilt)
    return len(bits(tree))

def namespace(src):
    ns={}
    exec(compile(src,'<fixture>','exec'),ns)
    return ns

class Syntax(unittest.TestCase):
    def test_rebuild_unified(self):
        source=(ROOT/'reference/unified.py').read_text()
        self.assertEqual(sha256(source.encode()).hexdigest(),'28ca6f3da7ad1634871adc7e8e08d01ec6194333e3f66d25cc91e19d22ae4f8b')
        output,info=spelling.shorten(source)
        self.assertEqual(sha256(output.encode()).hexdigest(),'18967e7f74d58bf69a5d9e0e3fa91c7a9efe6bf9695f15798807a3c6fa048dda')
        self.assertEqual(len(output.encode()),58933)
        self.assertEqual(check_inverse(source,output,info),1461)
        self.assertTrue(info['coalesced'])
        next(iter(info['coalesced'].values()))[0]=[0,'missing','bad']
        with self.assertRaises(ValueError):spelling.restore(output,info)

    def test_wrong_pass(self):
        with self.assertRaises(ValueError):
            spelling.shorten("def policy(): return 17","X")

    def test_hoist_does_not_change_scope(self):
        with self.assertRaises(ValueError):
            spelling.shorten("from math import pi\ndef policy(pi):return [" + '2*pi,'*20 + ']')
        out,info=spelling.shorten("def policy(pi):return ["+'2*pi,'*20+']')
        self.assertEqual(namespace(out)['policy'](3),[6]*20)
        self.assertNotIn('2 * pi',info['constants'].values())

    def test_spilled(self):
        source='''from math import pi
def policy(rgb,instruction,memory):
    return f(rgb,shift=memory)
def f(start,shift=2):
    out=[]
    def captured():return start+shift
    for n in range(3):
        tally=0
'''
        for i in range(57):
            source+=f'        a{i}=start+{i}+shift\n        if n%2:a{i}+=n\n        tally+=a{i}\n'
        source+='''        out.append(tally)
    return out,captured(),[(z+start) for z in out],shift
'''
        result,info=spelling.shorten(source)
        check_inverse(source,result,info)
        self.assertTrue(info['coalesced'])
        for a,b in [(0,0),(.2,3),(-.3,-5)]:
            self.assertEqual(namespace(source)['policy'](a,None,b),namespace(result)['policy'](a,None,b))
    def test_optimizer_boundary(self):
        source='def helper(x):\n    s=0\n'
        for i in range(90):
            source+=f'    a{i}=x+{i}\n    if x:a{i}+=x\n    s+=a{i}\n'
        source+='    return s\ndef policy(rgb,instruction,memory):return helper(rgb)\n'
        result,info=spelling.shorten(source)
        check_inverse(source,result,info)
        for a in (-.1,0,1):
            self.assertEqual(namespace(source)['policy'](a,None,0),namespace(result)['policy'](a,None,0))
    def test_exception_and_loop(self):
        source='''def policy(rgb,instruction,memory):return cycle(rgb,memory)
def cycle(seed,flag):
    result=[]
    h=seed
    for k in range(4):
        h+=k
        try:
            if flag: gated=h
            current=gated
        except UnboundLocalError:
            current=-7
'''
        for i in range(75):
            source+=f'        a{i}=current+h+{i}\n        result.append(a{i})\n'
        source+='    return result\n'
        result,info=spelling.shorten(source)
        check_inverse(source,result,info)
        for b in [True,False]:
            self.assertEqual(namespace(source)['policy'](7,None,b),namespace(result)['policy'](7,None,b))
    def test_float_literals_and_utf8(self):
        source="""from math import pi
def policy(rgb,instruction,memory):
    h='猫' in instruction
    x=1 if .2<rgb else 0
    return h,x,["""+'(-0.,0.,.006,2*pi,pi/2),'*20+"""'猫']\n"""
        result,info=spelling.shorten(source)
        check_inverse(source,result,info)
        f=namespace(source)['policy'];g=namespace(result)['policy']
        a=f(.3,'猫',None);b=g(.3,'猫',None)
        self.assertEqual(a,b)
        self.assertEqual(struct.pack('>d',b[2][0][0]),struct.pack('>d',-0.0))
    def test_no_hoist_unreachable_error(self):
        source='def policy():return ['+'1/0,'*15+']\n'
        out,info=spelling.shorten(source)
        check_inverse(source,out,info)
        with self.assertRaises(ZeroDivisionError):namespace(out)['policy']()
if __name__=='__main__':unittest.main(verbosity=2)
