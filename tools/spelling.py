"""Reversible lexical compacting passes for a checked, standalone RGB policy.
Run from the repository root with PYTHONPATH=tools. Does not execute the policy.
Output is ordinary source, without any dependency on this build script.
"""
import argparse
import ast
from hashlib import sha256
import io
import json
from pathlib import Path
import token
import tokenize
import tight as t
import bindings as live
from tight import require

def spelling(node, pi):
    """Conservative byte estimates for literal-only expressions and math.pi."""
    if isinstance(node,ast.Constant):
        if type(node.value) in (float,int):
            return t.numbers(repr(node.value))
        if type(node.value) is str:
            return repr(node.value)
    if isinstance(node,ast.Name) and node.id in pi:
        return 'd'
    if t.negative(node):
        return 'c' if ast.unparse(node)=='-1' else '-'+spelling(node.operand,pi)
    return ''

def static(node, pi):
    if isinstance(node,ast.Constant) and type(node.value)==str:
        return repr(node.value)
    if isinstance(node,ast.Tuple) and isinstance(node.ctx,ast.Load) and len(node.elts)>1:
        xs=[spelling(x,pi) for x in node.elts]
        if all(xs):return '('+','.join(xs)+')'
    if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Div,ast.Mult)):
        a,b=spelling(node.left,pi),spelling(node.right,pi)
        if not a or not b:return
        if a.startswith(("'",'"')) or b.startswith(("'",'"')):return
        if isinstance(node.op,ast.Div):
            if not isinstance(node.right,ast.Constant) or not node.right.value:return
            return a+'/'+b
        return a+'*'+b

def constants(tree,imports,module):
    """Hoist immutable literal expressions. Never execute or evaluate an input."""
    pi={a.asname or a.name for n in tree.body if isinstance(n,ast.ImportFrom)
        and n.module=='math' for a in n.names if a.name=='pi'}
    seq={}
    for n in ast.walk(tree):
        size=static(n,pi)
        if size and len(size)>2:
            key=ast.dump(n)
            seq.setdefault(key,(size,[]))[1].append(n)
    eligible=[]
    for key,(s,nodes) in sorted(seq.items()):
        cost=(len(s)-2)*len(nodes)-len(s)-4
        if cost>0:eligible.append((key,nodes[0]))
    used={getattr(n,k) for n,k in t.symbols(tree)}|module|set(imports)
    names={}; defs={}
    for i,(key,node) in enumerate(eligible):
        name='GEN12_CONST_'+str(i)
        require(name not in used,'reserved name')
        names[key]=name;defs[name]=ast.unparse(node)
    class Replace(ast.NodeTransformer):
        def visit(self,n):
            if type(n) in (ast.Constant,ast.BinOp,ast.Tuple) and (name:=names.get(ast.dump(n))):
                return ast.Name(id=name,ctx=ast.Load())
            return super().visit(n)
    Replace().visit(tree)
    at=sum(isinstance(n,t.IMPORTS) for n in tree.body)
    tree.body[at:at]=[ast.parse(k+'='+v).body[0] for k,v in defs.items()]
    module.update(defs)
    return defs

def unconstants(tree,defs):
    class Expand(ast.NodeTransformer):
        def visit_Name(self,n):
            if n.id in defs:
                require(isinstance(n.ctx,ast.Load),'literal alias rebound')
                return ast.parse(defs[n.id],mode='eval').body
            return n
    kept=[];found=set()
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            k=n.targets[0].id
            if k in defs:
                require(k not in found and ast.dump(n.value)==ast.dump(ast.parse(defs[k],mode='eval').body),'alias definition')
                found.add(k);continue
        kept.append(n)
    tree.body=kept
    require(set(defs)==found,'missing literal alias')
    return Expand().visit(tree)

def unsqueeze(tree,restore):
    for i,edits in restore.items():
        nodes=t.identifiers(tree.body[int(i)])
        for j,old,new in edits:
            n,field=nodes[j]
            require(isinstance(n,ast.Name) and n.id==new,'unexpected local occurrence')
            n.id=old
    return tree

def blanks(source):
    lines=source.splitlines()
    edits=[];prev=None
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if prev and prev.end[0]==tok.start[0] and prev.end[1]+1==tok.start[1]:
            if (prev.type==token.NAME and tok.type==token.NUMBER and tok.string.startswith('.')
                or prev.type==token.STRING and tok.type==token.NAME
                or prev.type==token.NAME and tok.type==token.STRING and prev.string.lower() not in {'br','rb','fr','rf','r','u','f','b'}):
                line=lines[tok.start[0]-1]
                left=len(line[:prev.end[1]].encode())
                edits.append((tok.start[0],left,tok.start[0],left+1,''))
        prev=tok
    return t.lexical.verify(ast.parse(source),t.lexical.replace(source,edits))

def restore(result,info):
    """Recover the canonical syntax tree from final source and offline map alone."""
    tree=unsqueeze(ast.parse(result),info['coalesced'])
    blocks={int(k):v for k,v in info['blocks'].items()}
    names=info['module']
    t.relabel(tree,info['keyword_sites'],blocks,True)
    back=t.inverse(names)
    for i,n in enumerate(tree.body):
        if isinstance(n,t.IMPORTS):
            for a in n.names:
                original=back[a.asname or a.name]
                a.asname=original if original!=a.name else None
        elif isinstance(n,t.DEFS):
            n.name=back[n.name]
            t.apply_names(t.identifiers(n),t.inverse(blocks[i]))
        elif isinstance(n.value,ast.Lambda):
            t.apply_names(((a,'id') for a in n.targets),back)
        else:
            t.apply_names(t.symbols(n),back)
    t.members(tree,t.inverse(info['members']))
    t.Restore(info['library'],info['methods']).visit(tree)
    return unconstants(tree,info['constants'])

def shorten(source,steps='CPGB'):
    require(isinstance(steps,str) and steps==''.join(k for k in 'CPGB' if k in steps),'unknown compaction pass or order')
    compile(source,'<input>','exec')
    tree=ast.parse(t.lexical.strip_docs(source))
    t.validate(tree)
    original=ast.dump(t.prepared(tree))
    imports,module=t.bindings(tree)
    attrs=t.motion_members(tree)
    consts=constants(tree,imports,module) if 'C' in steps else {}
    library=t.Library(tree,imports)
    library.bind(tree)
    module.update(library.aliases.values())
    methods=t.Methods(tree,imports)
    methods.bind(tree,module)
    before=ast.dump(tree)
    protected=t.call_sites(tree,imports)[0]
    names,blocks,sites=t.rename(tree,imports,module)
    if 'P' in steps:live.prioritize(tree,names,blocks,sites,protected)
    attrs=t.plan_members(tree,attrs)
    t.members(tree,attrs)
    edits=live.optimize(tree,names,blocks) if 'G' in steps else {}
    rendered=ast.unparse(ast.fix_missing_locations(tree))
    t.lexical.verify(tree,rendered)
    result=t.pack(t.lexical.compact_tokens(t.punctuation(rendered)))
    if 'B' in steps:result=blanks(result)
    t.lexical.verify(tree,result)
    parsed=unsqueeze(ast.parse(result),edits)
    checked=t.check_names(parsed,attrs,names,blocks,sites,before)
    rebuilt=t.Restore(library.aliases,methods.defs).visit(checked)
    require(ast.dump(unconstants(rebuilt,consts))==original,'expanded syntax tree mismatch')
    sizes={'source':len(source.encode()),'output':len(result.encode())}
    return result,dict(bytes=sizes,members=attrs,methods=methods.defs,library=library.aliases,module=names,blocks=blocks,keyword_sites=sites,constants=consts,coalesced=edits)

def distinct(files):
    # Resolve missing targets as well as existing aliases of the same inode.
    paths=[p.resolve() for p in files]
    existing=[(p.stat().st_dev,p.stat().st_ino) for p in paths if p.exists()]
    return len(paths)==len(set(paths)) and len(existing)==len(set(existing))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--map-file",type=Path)
    parser.add_argument("--steps",default="CPGB",
                        help="C immutable expressions, P name priority, G shared slots, B spacing")
    args=parser.parse_args()
    targets=[args.source.resolve(),args.output.resolve()]
    if args.map_file:targets.append(args.map_file.resolve())
    if not distinct(targets):
        parser.error("source, output and optional map must be distinct")
    result,info=shorten(args.source.read_text(encoding="utf8"),args.steps)
    args.output.write_bytes(result.encode("utf8"))
    if args.map_file:
        if not distinct(targets):
            parser.error("map aliases the output")
        args.map_file.write_text(json.dumps(info,sort_keys=True,indent=2)+"\n",encoding="utf8")
    print(json.dumps({**info["bytes"],"sha256":sha256(result.encode()).hexdigest()}))


if __name__=="__main__":
    main()
