"""Test removal of optional parentheses by requiring identical AST and warning-free compilation."""
import ast
import warnings
import tight as t
from tight import require

def shorten(source):
    tree=ast.parse(source)
    lines=source.splitlines()
    candidates=[]
    star={arg for n in ast.walk(tree) if isinstance(n,ast.Call) for arg in n.args}
    for n in ast.walk(tree):
        if isinstance(n,(ast.If,ast.While)) and isinstance(n.test,ast.NamedExpr):
            x=n.test
            candidates.append((x,' '))
        if (isinstance(n,ast.NamedExpr) or isinstance(n,ast.Starred) and n in star) and isinstance(n.value,(ast.IfExp,ast.BinOp)):
            candidates.append((n.value,''))
    edits=[]
    for x,blank in candidates:
        if x.lineno!=x.end_lineno:continue
        line=lines[x.lineno-1];l,r=x.col_offset-1,x.end_col_offset
        if l>=0 and line[l:l+1]=='(' and line[r:r+1]==')':
            edits.extend([(x.lineno,l,x.lineno,l+1,blank),(x.lineno,r,x.lineno,r+1,'')])
    result=t.lexical.replace(source,edits)
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        t.lexical.verify(tree,result)
    return result,len(edits)//2
