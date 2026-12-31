"""One-byte colors for local LOAD_FAST/STORE_FAST names with disjoint liveness."""
import ast,collections,dis,string,sys
from types import CodeType
import bindings as live
import tight as t
from tight import require

ALPHABET=string.ascii_letters+'_'

def globals_used(code):
    # Only lexical loads, never attribute names. A global used by a child
    # would become a cell in the parent if it acquired a local binding here.
    for op in dis.get_instructions(code):
        if op.opname in ('LOAD_GLOBAL','LOAD_NAME'):yield op.argval
    for child in code.co_consts:
        if isinstance(child,CodeType):yield from globals_used(child)

def admissible(f):
    require(sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12),'CPython 3.12 only')
    require(isinstance(f,ast.FunctionDef) and f.name!='policy','protected entry point')
    source=live.code_for(f)
    fixed,edges=live.graph(source)
    fixed.update(getattr(n,k) for n,k in t.symbols(f.args))
    for n in ast.walk(f):
        if n is not f and isinstance(n,(ast.FunctionDef,ast.Lambda,ast.GeneratorExp,ast.NamedExpr,ast.ClassDef)):
            fixed.update(getattr(item,k) for item,k in t.symbols(n))
    fast=set(source.co_varnames)
    available=fast-fixed
    reserved=(fast-available)|set(source.co_cellvars)|set(source.co_freevars)|set(globals_used(source))
    used={v for n in ast.walk(f) if isinstance(n,ast.Name) and (v:=n.id) in available}
    return source,edges,used,sorted(set(ALPHABET)-reserved)

def propose(f):
    if not any(isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store) and len(n.id)>1 for n in ast.walk(f)):return {}
    before,edges,candidates,colors=admissible(f)
    counts=collections.Counter(n.id for n in ast.walk(f) if isinstance(n,ast.Name))
    best={};saving=0
    long=sorted((v for v in candidates if len(v)>1),key=lambda v:(-counts[v]*(len(v)-1),v))
    if not long:return {}
    # Do not rename parameters or reuse them here. The original CPGB map may
    # already have an allocation for an argument slot. Those stay untouched.
    for compact in (False,True):
        pool={color:set() for color in colors}
        move={}
        for v in sorted(candidates,key=lambda x:(-counts[x],x)):
            if len(v)>1:continue
            if v not in pool:break
            chosen=v
            if compact:
                possible=[k for k,users in pool.items() if users and users.isdisjoint(edges[v])]
                if possible:chosen=min(possible,key=lambda k:(-len(pool[k]),k))
            pool[chosen].add(v)
            if v!=chosen:move[v]=chosen
        else:
            for v in long:
                possible=[k for k,users in pool.items() if users.isdisjoint(edges[v])]
                if not possible:continue
                chosen=min(possible,key=lambda k:(bool(pool[k]),len(pool[k]),k))
                pool[chosen].add(v);move[v]=chosen
            benefit=sum((len(k)-len(v))*counts[k] for k,v in move.items())
            if benefit>saving:best=move;saving=benefit
    return best

def validate(f,after,move):
    before,edges,allowed,pool=admissible(f)
    require(set(move)<=allowed and set(move.values())<=set(pool),'protected binding or shadowed global')
    for name in allowed:
        for other in edges[name]:
            require(move.get(name,name)!=move.get(other,other),'overlapping fast slots')
    # Tie every CPython instruction back to the unaltered function, including
    # nested bytecode, exception boundaries, constant values and closure cells.
    live.verify_translation(before,live.code_for(after),move)

def edits_for(f,move):
    return [[i,n.id,move[n.id]] for i,(n,k) in enumerate(t.identifiers(f)) if isinstance(n,ast.Name) and n.id in move]

def squeeze(source):
    tree=ast.parse(source);changes={};replacements=[]
    for i,f in enumerate(tree.body):
        if not isinstance(f,ast.FunctionDef) or f.name=='policy':continue
        move=propose(f)
        if not move:continue
        edits=edits_for(f,move)
        ids=t.identifiers(f)
        for j,old,new in edits:replacements.append(t.lexical.edit(ids[j][0],new))
        changes[str(i)]={'renames':move,'sites':edits}
    result=t.lexical.replace(source,replacements)
    check=undo(ast.parse(result),changes)
    require(ast.dump(check)==ast.dump(tree),'cannot reverse slot allocation')
    return result,changes

def undo(tree,changes):
    import copy
    for idx,entry in changes.items():
        f=tree.body[int(idx)]
        after=copy.deepcopy(f)
        move=entry['renames']
        ids=t.identifiers(f)
        for j,old,new in entry['sites']:
            n,k=ids[j]
            require(isinstance(n,ast.Name) and n.id==move[old]==new,'slot occurrence mismatch')
            n.id=old
        require(edits_for(f,move)==entry['sites'],'partial substitution')
        validate(f,after,move)
    return tree
