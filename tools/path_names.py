"""Reuse an existing trusted library prefix when defining other path aliases."""
import ast
import tight as t
from tight import require

def bindings(tree,info):
    # Use only declarations recorded by the standard CPGB library pass,
    # situated in a contiguous module-initialization run after imports.
    aliases=info['library'];names=info['module']
    libs={a.name:a.asname or a.name for n in tree.body if isinstance(n,ast.Import) for a in n.names}
    numpy=names['np']
    require(libs.get('numpy')==numpy,'numpy import mismatch')
    lookup={names[v]:path for path,v in aliases.items() if path.startswith('np.')}
    constants={names[v] for v in aliases.values()}
    methods={names[t.PREFIX+k] for k in info['methods']}
    seen=set();prefixes={};out=[]
    for i,n in enumerate(tree.body):
        if isinstance(n,t.IMPORTS):continue
        if not (isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)):break
        var=n.targets[0].id
        if var not in constants|methods:break
        require(var not in seen and var!=numpy,'duplicate prefix binding')
        seen.add(var)
        if var not in lookup:continue
        path=lookup[var];expected=numpy+path[2:]
        require(ast.dump(n.value)==ast.dump(ast.parse(expected,mode='eval').body),'untrusted library expression')
        parent=path.rpartition('.')[0]
        if parent in prefixes and len(prefixes[parent])<len(expected.rpartition('.')[0]):
            out.append([i,expected.rpartition('.')[0],prefixes[parent]])
        prefixes[path]=var
    require(set(lookup)<=seen,'missing library binding')
    return out

def shorten(source,info):
    tree=ast.parse(source)
    rows=bindings(tree,info)
    changes=[t.lexical.edit(tree.body[j].value.value,dest) for j,old,dest in rows]
    result=t.lexical.replace(source,changes)
    require(ast.dump(undo(ast.parse(result),info,rows))==ast.dump(tree),'path inverse mismatch')
    return result,rows

def undo(tree,info,rows):
    for j,old,dest in rows:
        n=tree.body[j]
        require(isinstance(n,ast.Assign) and isinstance(n.value,ast.Attribute) and isinstance(n.value.value,ast.Name)
                and n.value.value.id==dest,'wrong prefix source')
        n.value.value=ast.parse(old,mode='eval').body
    require(bindings(tree,info)==rows,'unjustified prefix abbreviation')
    return tree
