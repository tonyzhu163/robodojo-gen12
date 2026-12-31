"""Restricted function-to-lambda spelling for the locked code-only controller.

Only module helpers called directly on CPython 3.12 are eligible. The original
def, its argument list and its return expression are recoverable from the
published source and the offline build map. A traceback may show <lambda>.
As elsewhere in the compactor, reflective name lookups are out of scope.
"""
import ast
from collections import Counter
import copy
import dis
import sys
from types import CodeType

import bindings
import tight
from tight import require


def codes(code):
    yield code
    for cell in code.co_consts:
        if isinstance(cell, CodeType):
            yield from codes(cell)


def eligible(tree):
    require(sys.implementation.name == 'cpython' and sys.version_info[:2] == (3,12),
            'CPython 3.12 only')
    code = compile(ast.fix_missing_locations(tree), '<calls>', 'exec')
    called, excluded, writes = set(), {'policy'}, Counter()
    for frame in codes(code):
        for op in dis.get_instructions(frame):
            # A direct call loads NULL along with the callable. Reject every
            # other way the helper can be used as a first-class function.
            if op.opname == 'LOAD_GLOBAL' and op.arg & 1:
                called.add(op.argval)
            elif op.opname in ('LOAD_GLOBAL','LOAD_NAME','LOAD_FROM_DICT_OR_GLOBALS',
                               'STORE_GLOBAL','DELETE_GLOBAL'):
                excluded.add(op.argval)
            if frame is code and op.opname in ('STORE_NAME','DELETE_NAME'):
                writes[op.argval] += 1
    for pos, f in enumerate(tree.body):
        if not isinstance(f, ast.FunctionDef) or f.name in excluded:
            continue
        if f.name not in called or writes[f.name] != 1:
            continue
        if f.decorator_list or f.returns or f.type_comment or f.type_params:
            continue
        if any(arg.annotation for arg in ast.walk(f.args) if isinstance(arg,ast.arg)):
            continue
        if len(f.body) != 1 or not isinstance(f.body[0], ast.Return) or f.body[0].value is None:
            continue
        if any(isinstance(n,(ast.Yield,ast.YieldFrom,ast.Await)) for n in ast.walk(f)):
            continue
        yield pos, f.name


def shorten(source):
    require(source.isascii(), 'expected ASCII compactor output')
    tree, edits, table = ast.parse(source), [], []
    lines = source.splitlines()
    for pos, name in eligible(tree):
        f = tree.body[pos]
        if f.lineno != f.end_lineno:
            continue
        statement = lines[f.lineno-1][f.col_offset:f.end_col_offset]
        prefix = 'def '+name+'('
        if not statement.startswith(prefix) or '):return' not in statement:
            continue
        args, expr = statement[len(prefix):].split('):return',1)
        left = name+'=lambda'+(' '+args if args else '')+':'
        right = expr.lstrip()
        expected = ast.Lambda(args=f.args,body=f.body[0].value)
        for word in (left+right, left+'('+right+')'):
            try:
                parsed = ast.parse(word).body
            except SyntaxError:
                continue
            if len(parsed) != 1 or not isinstance(parsed[0], ast.Assign):
                continue
            if ast.dump(parsed[0].value) != ast.dump(expected):
                continue
            if len(word) < len(statement):
                edits.append(tight.lexical.edit(f,word))
                table.append([pos,name])
            break
    result = tight.lexical.replace(source,edits)
    require(ast.dump(undo(ast.parse(result),table)) == ast.dump(tree),'function inverse mismatch')
    return result,table


def undo(tree, table):
    written = copy.deepcopy(tree)
    seen = set()
    for pos,name in table:
        require(type(pos) is int and 0 <= pos < len(tree.body) and pos not in seen,
                'invalid expression index')
        seen.add(pos)
        n = tree.body[pos]
        require(isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
                and n.targets[0].id==name and isinstance(n.value,ast.Lambda),'wrong expression binding')
        body=ast.copy_location(ast.Return(value=n.value.body),n.value.body)
        tree.body[pos]=ast.copy_location(ast.FunctionDef(name=name,args=n.value.args,body=[body],
                         decorator_list=[],returns=None,type_comment=None,type_params=[]),n)
    ast.fix_missing_locations(tree)
    allowed = set(eligible(tree))
    require(all((i,name) in allowed for i,name in table),'escaping helper or entry point')
    a,b = (compile(t,'<expressions>','exec') for t in (tree,written))
    bindings.verify_translation(a,b,{})
    for old,new in zip(codes(a),codes(b),strict=True):
        require(old.co_varnames == new.co_varnames and old.co_code == new.co_code
                and old.co_names == new.co_names and old.co_posonlyargcount == new.co_posonlyargcount,
                'different instructions or names')
    return tree
