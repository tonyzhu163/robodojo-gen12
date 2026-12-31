"""Compact a self-contained Python 3.12 policy into a separate source file.

Only policy is an external entry point. Assumes ordinary Python functions without
reflection, frame inspection, decorators that read source or observable line
numbers. The map records every identifier change. Review the candidate and
replay it before any use in simulation. This tool never runs the input.
"""

import argparse
import ast
import builtins
from collections import Counter
import io
import itertools
import json
import keyword
from pathlib import Path
import string
import symtable
import token
import tokenize
import unicodedata


def replace(source, edits):
    # AST offsets are UTF-8 bytes, not character indices.
    data = source.encode()
    starts = list(itertools.accumulate([0] + [len(line) for line in data.splitlines(True)]))
    for line, col, end_line, end_col, text in sorted(edits, reverse=True):
        data = data[:starts[line-1]+col] + text.encode() + data[starts[end_line-1]+end_col:]
    return data.decode()


def edit(node, text):
    return node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, text


def verify(tree, result):
    # Compare the full expression tree including keyword and attribute names.
    if ast.dump(ast.parse(result)) != ast.dump(tree):
        raise ValueError("Unexpected syntax tree change")
    compile(result, "<short>", "exec")
    return result


def strip_docs(source):
    tree = ast.parse(source)
    if any(key in source for key in ('__doc__', 'getdoc', 'getattr', 'help(')):
        return source
    lines = source.split('\n')
    edits = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if ast.get_docstring(node, clean=False) is None:
            continue
        doc = node.body[0]
        tail = lines[doc.end_lineno-1].encode()[doc.end_col_offset:].strip()
        if len(node.body) == 1 or tail.startswith(b';'):
            node.body[0] = ast.Pass()
            edits.append(edit(doc, "pass"))
        else:
            node.body.pop(0)
            edits.append(edit(doc, ""))
    return verify(tree, replace(source, edits))


def compact_tokens(source):
    """One space per indent, no line continuations. Leave string contents alone."""
    depth = 0
    lines, row = [], []
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    physical = io.StringIO(source).readlines()
    for part in tokens:
        kind, s = part.type, part.string
        if kind == token.INDENT:
            depth += 1
        elif kind == token.DEDENT:
            depth -= 1
        elif kind == token.NEWLINE:
            if row:
                lines.append((depth, ''.join(row), start))
                row = []
        elif kind not in (token.NL, token.COMMENT, token.ENDMARKER):
            if kind == token.FSTRING_START:
                # Includes debug expressions whose exact spelling is observable.
                level = 1
                while level:
                    last = next(tokens)
                    level += (last.type == token.FSTRING_START) - (last.type == token.FSTRING_END)
                i, col = part.start
                j, end = last.end
                s = ''.join(physical[i-1:j-1])+physical[j-1][:end]
                s, kind = s[col:], token.STRING
            if not row:
                start = part.start
            if row:
                word = (token.NUMBER, token.NAME, token.STRING)
                if ((prev in word and kind in word)
                    or (prev == kind == token.OP and (old+s in token.EXACT_TOKEN_TYPES or old+s == '..'))
                    or (old == '.' and kind == token.NUMBER)
                    or (prev == token.NUMBER and s == '.')):
                    row.append(' ')
            row.append(s)
            prev, old = kind, s

    out = []
    # Pack short runs of simple statements and inline single-row suites.
    simple = {(n.lineno, n.col_offset) for n in ast.walk(ast.parse(source)) if isinstance(n, ast.stmt)
              and not hasattr(n, 'body') and not isinstance(n, ast.Match)}
    packed = []
    for d, text, line in lines:
        if (d and line in simple and packed and packed[-1][0] == d
                and packed[-1][2] in simple and not packed[-1][1].endswith(';')
                and len(packed[-1][1])+len(text) < 145):
            prev = packed.pop()
            text = prev[1] + ';' + text
        packed.append((d, text, line))
    lines = packed
    for i, (d, text, start) in enumerate(lines):
        if (out and start in simple and lines[i-1][0] == d-1 and lines[i-1][1].endswith(':')
                and (i+1 == len(lines) or lines[i+1][0] < d)):
            out[-1] += text
        else:
            out.append(' '*d + text)
    return verify(ast.parse(source), '\n'.join(out)+'\n')


def helpers(source):
    """Give internal module functions unused spellings. No attribute edits."""
    root = ast.parse(source)
    nodes = list(ast.walk(root))
    if any(isinstance(n, (ast.Global, ast.Nonlocal, ast.JoinedStr, ast.Match,
                          ast.TypeAlias)) for n in nodes):
        return source, {}
    defs = {f.name: f for f in root.body if isinstance(f, ast.FunctionDef)
            and not (f.decorator_list or f.type_params or f.name.startswith('__'))}
    taken = {t.string for t in tokenize.generate_tokens(io.StringIO(source).readline)
             if t.type == token.NAME}
    # Keep shadowed names and external interfaces. An unused ASCII name cannot
    # capture an existing reference, even in a comprehension or a closure.
    bound = {'policy', *vars(builtins)}
    refs = Counter()
    for n in nodes:
        if isinstance(n, ast.Name):
            if isinstance(n.ctx, ast.Load):
                refs[n.id] += 1
            else:
                bound.add(n.id)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, ast.alias):
            bound.add(n.asname or n.name.split('.')[0])
        elif isinstance(n, ast.ExceptHandler):
            bound.add(n.name)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n is not defs.get(n.name):
                bound.add(n.name)
    letters = string.ascii_letters
    choices = itertools.chain(letters, (a+b for a in letters for b in letters))
    available = (x for x in choices if x not in taken and not keyword.iskeyword(x))
    possible = sorted((x for x in defs.keys()-bound if len(x)>1),
                      key=lambda x: (-refs[x], -len(x), x))
    aliases = {k: v for k, v in zip(possible, available) if len(k) > len(v)}
    edits = []
    for old, new in aliases.items():
        f = defs[old]
        # The input is already formatted to "def name(...".
        edits.append((f.lineno, 4, f.lineno, 4+len(old.encode()), new))
        f.name = new
    for n in nodes:
        if isinstance(n, ast.Name) and n.id in aliases:
            n.id = aliases[n.id]
            edits.append(edit(n, n.id))
    return verify(root, replace(source, edits)), aliases


def shorten_locals(source):
    """Use one injection per outer function, including its closures.

    A short name must be absent from the entire subtree, including bindings
    in nested functions, comprehension targets, globals and free variables.
    Skip bindings with name-specific syntax instead of guessing their scope.
    """
    root = ast.parse(source)
    edits, maps = [], {}
    keywords = {n.arg for n in ast.walk(root) if isinstance(n, ast.keyword)}
    tables = symtable.symtable(source, '<policy>', 'exec')
    # Preserve all argument names in the presence of **kwargs, otherwise
    # protect every explicitly passed keyword and the complete public API.
    scopes = [(root, tables)]
    for parent, table in scopes:
        children = {(c.get_name(), c.get_lineno()): c for c in table.get_children()}
        for fn in parent.body:
            if isinstance(fn, ast.ClassDef) and not fn.type_params:
                scopes.append((fn, children[fn.name, fn.lineno]))
            if not isinstance(fn, ast.FunctionDef) or fn.decorator_list or fn.type_params:
                continue
            scope = children[fn.name, fn.lineno]
            body = ast.Module(body=fn.body, type_ignores=[])
            nodes = list(ast.walk(body))
            if any(isinstance(n, (ast.ClassDef, ast.Import, ast.ImportFrom, ast.Global,
                                  ast.Nonlocal, ast.Match, ast.JoinedStr, ast.TypeAlias,
                                  ast.AsyncFunctionDef)) for n in nodes):
                continue
            names = Counter(n.id for n in nodes if isinstance(n, ast.Name))
            fixed = {n.name for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            fixed.update(n.arg for n in nodes if isinstance(n, ast.arg))
            fixed.update(n.name for n in nodes if isinstance(n, ast.ExceptHandler))
            args = fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
            if fn.name == 'policy' or None in keywords or fn.args.vararg or fn.args.kwarg:
                fixed.update(scope.get_parameters())
            else:
                fixed.update(n.arg for n in args if n.arg in keywords or n.annotation)
                names.update(n.arg for n in args)
            candidates = set(scope.get_locals()) - fixed
            fresh = (x for x in string.ascii_letters if x not in names and x not in fixed and x not in keywords)
            order = sorted((x for x in candidates if len(x)>1 and not x.startswith('__') and x in names),
                           key=lambda x: (-names[x], x))
            mapping = dict(zip(order, fresh))
            if mapping:
                maps[f'{fn.name}@{fn.lineno}'] = mapping
                for arg in args:
                    if arg.arg in mapping:
                        arg.arg = mapping[arg.arg]
                        edits.append(edit(arg, arg.arg))
                for n in nodes:
                    if isinstance(n, ast.Name) and n.id in mapping:
                        n.id = mapping[n.id]
                        edits.append(edit(n, n.id))
    return verify(root, replace(source, edits)), maps


def shorten(source):
    compile(source, '<input>', 'exec')
    docs = strip_docs(source)
    formatted = compact_tokens(docs)
    dynamic = {'globals', 'locals', 'vars', 'eval', 'exec', 'dir', 'getattr', 'inspect',
               '__name__', '__qualname__', '__dict__', '__signature__', '__annotations__'}
    # Python normalizes identifiers before name resolution. Leave the original
    # spelling alone if a lookalike could alias a generated short name.
    normalized = all(unicodedata.is_normalized('NFKC', t.string)
                     for t in tokenize.generate_tokens(io.StringIO(source).readline)
                     if t.type == token.NAME)
    if not normalized or any(
        isinstance(n, ast.alias) and n.name in dynamic | {'*'} or
        isinstance(n, ast.Name) and n.id in dynamic or
        isinstance(n, ast.Attribute) and n.attr in dynamic
        for n in ast.walk(ast.parse(source))
    ):
        short, result, aliases, names = formatted, formatted, {}, {}
    else:
        short, aliases = helpers(formatted)
        result, names = shorten_locals(short)
    sizes = {k: len(s.encode()) for k, s in zip(
        ('source', 'docs', 'format', 'helpers', 'locals'), (source, docs, formatted, short, result))}
    return result, {'bytes': sizes, 'helpers': aliases, 'names': names}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--map-file', type=Path)
    args = parser.parse_args()
    files = [f for f in (args.input, args.output, args.map_file) if f]
    for a, b in itertools.combinations(files, 2):
        if a.resolve() == b.resolve() or (a.exists() and b.exists() and a.samefile(b)):
            parser.error("use separate input, output and map files")
    result, report = shorten(args.input.read_bytes().decode('utf-8'))
    args.output.write_bytes(result.encode())
    if args.map_file:
        args.map_file.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report['bytes']))


if __name__ == '__main__':
    main()
