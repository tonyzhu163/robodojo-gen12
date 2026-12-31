"""Assign single-letter slots to non-overlapping local temporaries.

Independent static analyses use CPython's control-flow graph and instruction
sequence. Function signatures, globals, cell variables, comprehension bindings,
unbound reads and nested references are protected. An unused parameter
slot can hold a temporary after the last possible use of the argument.
"""
import ast
import dis
import sys
from collections import Counter,defaultdict
from types import CodeType
import tight as t
from tight import require

def graph(code):
    ops=list(dis.get_instructions(code))
    # Protect delete and unbound exception semantics. CPython 3.12
    # inlines comprehensions, saving and clearing their targets explicitly.
    protected=set()
    protected.update(code.co_cellvars)
    for op in ops:
        if op.opcode in dis.haslocal and op.opname not in ('LOAD_FAST','STORE_FAST'):
            protected.add(op.argval)
    blocks=dis.Bytecode(code).exception_entries
    live_in=defaultdict(set);live_out=defaultdict(set)
    successors={}
    for i,op in enumerate(ops):
        edges=set()
        if op.opcode in dis.hasjabs or op.opcode in dis.hasjrel:edges.add(op.argval)
        if (i+1<len(ops) and op.opname not in ('JUMP_FORWARD','JUMP_BACKWARD',
                'JUMP_BACKWARD_NO_INTERRUPT','RETURN_VALUE','RETURN_CONST','RAISE_VARARGS','RERAISE')):
            edges.add(ops[i+1].offset)
        for item in blocks:
            if item.start<=op.offset<item.end:edges.add(item.target)
        successors[op.offset]=edges
    changed=True
    while changed:
        changed=False
        for op in reversed(ops):
            at=op.offset
            after=set().union(*(live_in[k] for k in successors[at]))
            before=after.copy()
            if op.opname=='STORE_FAST':before.discard(op.argval)
            if op.opname.startswith('LOAD_FAST'):before.add(op.argval)
            if before!=live_in[at] or after!=live_out[at]:changed=True
            live_in[at]=before;live_out[at]=after
    conflict=defaultdict(set)
    for op in ops:
        if op.opname!='STORE_FAST':continue
        for other in live_out[op.offset]:
            if other!=op.argval:
                conflict[other].add(op.argval);conflict[op.argval].add(other)
    return protected,conflict

def code_for(f):
    mod=ast.Module(body=[f],type_ignores=[])
    result=compile(ast.fix_missing_locations(mod),'<coalesce>','exec')
    return next(c for c in result.co_consts if isinstance(c,CodeType) and c.co_name==f.name)

def verify_translation(before,after,mapping):
    require(before.co_argcount==after.co_argcount and before.co_kwonlyargcount==after.co_kwonlyargcount
            and before.co_freevars==after.co_freevars and before.co_cellvars==after.co_cellvars
            and before.co_flags==after.co_flags and before.co_exceptiontable==after.co_exceptiontable,
            'scope or control-flow change')
    for x,y in zip(dis.get_instructions(before),dis.get_instructions(after),strict=True):
        require((x.opname,x.offset)==(y.opname,y.offset),'instruction mismatch')
        if x.opcode in dis.haslocal:
            require(mapping.get(x.argval,x.argval)==y.argval,'wrong local substitution')
        elif x.opcode in dis.hasfree:
            require(x.argval==y.argval,'changed capture')
        elif x.opcode in dis.hasname:
            require(x.argval==y.argval,'changed lookup')
        else:
            require(x.arg==y.arg,'changed operand')
    for x,y in zip(before.co_consts,after.co_consts,strict=True):
        if isinstance(x,CodeType):verify_translation(x,y,{})
        else:require(type(x) is type(y) and repr(x)==repr(y),'constant mismatch')

def optimize(tree,names,blocks):
    require(sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12),
            'liveness allocator requires CPython 3.12')
    undo={}
    for i,f in enumerate(tree.body):
        if not isinstance(f,ast.FunctionDef) or f.name=='policy':continue
        locals_={v for k,v in blocks[i].items() if k not in names and k not in t.FIXED}
        if all(len(x)==1 for x in locals_):continue
        before=code_for(f)
        fixed,edges=graph(before)
        for item in ast.walk(f):
            if item is f:continue
            if isinstance(item,(ast.FunctionDef,ast.ClassDef,ast.Lambda,ast.GeneratorExp,ast.NamedExpr)):
                fixed.update(getattr(n,k) for n,k in t.symbols(item))
        arguments={n.arg for n in ast.walk(f.args) if isinstance(n,ast.arg)}
        fixed.update(n.id for n in ast.walk(f.args) if isinstance(n,ast.Name))
        # Python's signature and all nested scopes keep their original names.
        available=(locals_ & set(before.co_varnames))-fixed
        donors={k:{k} for k in sorted(available) if len(k)==1}
        freq=Counter(n.id for n in ast.walk(f) if isinstance(n,ast.Name))
        mapping={}
        for old in sorted(available,key=lambda k:(-len(k),-freq[k],k)):
            if len(old)<=1 or old in arguments:continue
            pool=[n for n,g in donors.items() if not g.intersection(edges[old])]
            if pool:
                dest=min(pool,key=lambda n:(len(edges[n]),n))
                donors[dest].add(old)
                mapping[old]=dest
        changes=[]
        for j,(n,field) in enumerate(t.identifiers(f)):
            if isinstance(n,ast.Name) and n.id in mapping:
                changes.append((j,n.id,mapping[n.id]));n.id=mapping[n.id]
        if changes:
            # Moving a fast slot across CPython's 64-local optimization boundary
            # can replace LOAD_FAST_CHECK with LOAD_FAST. Keep the stricter
            # identity test and fall back to the original injection on any drift.
            try:
                verify_translation(before,code_for(f),mapping)
            except ValueError:
                symbols=t.identifiers(f)
                for j,old,new in changes:
                    node,field=symbols[j]
                    require(node.id==new,'cannot roll back slot spelling')
                    node.id=old
            else:
                undo[i]=changes
    return undo

def prioritize(tree,names,blocks,sites,protected):
    """Spend one-byte spellings first on names that cannot share a slot."""
    t.relabel(tree,sites,blocks,True)
    for i,f in enumerate(tree.body):
        if not isinstance(f,ast.FunctionDef) or f.name=='policy':continue
        block=blocks[i]
        local={v for k,v in block.items() if k not in names and k not in t.FIXED and k not in protected}
        if all(len(x)==1 for x in local):continue
        code=code_for(f)
        fixed,edges=graph(code)
        for n in ast.walk(f):
            if n is not f and isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.Lambda,ast.GeneratorExp,ast.NamedExpr)):
                fixed.update(getattr(a,k) for a,k in t.symbols(n))
        fixed.update(getattr(n,k) for n,k in t.symbols(f.args))
        fixed.update(local-set(code.co_varnames))
        freq=Counter(getattr(n,k) for n,k in t.identifiers(f))
        order=sorted(local,key=lambda k:(k not in fixed,-freq[k],-len(edges[k]),k))
        choice=sorted(local,key=lambda k:(len(k),k))
        move=dict(zip(order,choice))
        t.apply_names(t.identifiers(f),move)
        blocks[i]={k:move.get(v,v) for k,v in block.items()}
        t.inverse(blocks[i])
    t.relabel(tree,sites,blocks)
