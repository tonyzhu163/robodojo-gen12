"""Offline, reversible integer spellings for the locked OpenCV wheel."""
import ast
import cv2
import sys
from importlib.metadata import version
from pathlib import Path
import tomllib
from hashlib import sha256
import tight as t
from tight import require

LOCK='10c7bfdf9a04ffd2112d9615e267219ddecabda0cb4954dcfe74ac6bbce39683'
DIST='opencv-python-headless'
WHEEL='4.11.0.86'
MODULE='4.11.0'
ENUM={
 'CHAIN_APPROX_NONE':1, 'CHAIN_APPROX_SIMPLE':2,
 'COLOR_RGB2GRAY':7, 'COLOR_RGB2HSV':41, 'CV_32F':5, 'DIST_L2':2,
 'HOUGH_GRADIENT_ALT':4, 'INTER_NEAREST':0, 'MORPH_CLOSE':3,
 'MORPH_ELLIPSE':2, 'MORPH_OPEN':2, 'RETR_EXTERNAL':0, 'RETR_LIST':1,
}

def check(cv=cv2,lock=Path(__file__).resolve().parents[1]/'uv.lock'):
    require(sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12),'use CPython 3.12')
    require(sha256(lock.read_bytes()).hexdigest()==LOCK,'dependency lock drift')
    wheels=[p['version'] for p in tomllib.loads(lock.read_text())['package'] if p['name']==DIST]
    require(wheels==[WHEEL] and version(DIST)==WHEEL and cv.__version__==MODULE,'OpenCV pin mismatch')
    for key,value in ENUM.items():
        actual=getattr(cv,key,None)
        require(type(actual) is int and actual==value,'OpenCV constant drift '+key)
    return dict(distribution=DIST,version=WHEEL,module=MODULE,values=ENUM.copy())

def canonical(source):
    compile(source,'<source>','exec')
    tree=ast.parse(t.lexical.strip_docs(source))
    t.validate(tree)
    tree=t.prepared(tree)
    t.bindings(tree)
    return tree

def paths(n,path=()):
    yield path,n
    for key,v in ast.iter_fields(n):
        if isinstance(v,ast.AST):yield from paths(v,path+(key,))
        elif isinstance(v,list):
            for j,val in enumerate(v):
                if isinstance(val,ast.AST):yield from paths(val,path+(key,j))

def field(node,key):
    if type(key) is int:
        require(isinstance(node,list) and 0<=key<len(node),'invalid enum index')
        return node[key]
    require(isinstance(node,ast.AST) and type(key) is str and key in node._fields,'invalid enum path')
    return getattr(node,key)

def cvenv(tree):
    imports,_=t.bindings(tree)
    require([k for k,v in imports.items() if v=='cv2']==['cv2'],'require direct cv2 import')
    parent={kid:p for p in ast.walk(tree) for kid in ast.iter_child_nodes(p)}
    for n in ast.walk(tree):
        if isinstance(n,ast.Name) and n.id=='cv2':
            p=parent[n]
            require(isinstance(p,ast.Attribute) and p.value is n and isinstance(p.ctx,ast.Load),'cv2 escaped or mutated')
            if p.attr not in ENUM:
                call=parent[p]
                require((p.attr=='error' and isinstance(call,ast.ExceptHandler)) or (isinstance(call,ast.Call) and call.func is p) or (isinstance(call,ast.keyword) and call.arg=='key' and p.attr=='contourArea'),'unexpected cv2 value '+p.attr)
    return parent

def records(tree):
    cvenv(tree)
    return [[list(path),n.attr] for path,n in paths(tree) if isinstance(n,ast.Attribute)
        and isinstance(n.value,ast.Name) and n.value.id=='cv2' and n.attr in ENUM]

def pin(source):
    runtime=check()
    original=canonical(source)
    refs=records(original)
    # Edit the unstripped input so the intermediate preserves all comments.
    raw=ast.parse(source)
    edits=[t.lexical.edit(n,str(ENUM[n.attr])) for n in ast.walk(raw) if isinstance(n,ast.Attribute)
        and isinstance(n.value,ast.Name) and n.value.id=='cv2' and n.attr in ENUM]
    require(len(edits)==len(refs),'inconsistent source reference count')
    result=t.lexical.replace(source,edits)
    info={'runtime':runtime,'sites':refs}
    require(ast.dump(unpin(canonical(result),info))==ast.dump(original),'enum inverse mismatch')
    return result,info

def unpin(tree,info):
    runtime=check()
    require(info['runtime']==runtime and all(type(v) is int for v in info['runtime']['values'].values()),'bad pin metadata')
    require(not records(tree),'unreplaced enum')
    for path,key in info['sites']:
        require(key in ENUM and path,'unapproved enum')
        owner=tree
        for segment in path[:-1]:owner=field(owner,segment)
        target=field(owner,path[-1])
        require(isinstance(target,ast.Constant) and type(target.value) is int and target.value==ENUM[key],'wrong literal for '+key)
        value=ast.Attribute(value=ast.Name(id='cv2',ctx=ast.Load()),attr=key,ctx=ast.Load())
        if type(path[-1]) is int:owner[path[-1]]=value
        else:setattr(owner,path[-1],value)
    require(records(tree)==info['sites'],'wrong enum provenance')
    return tree
