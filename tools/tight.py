"""Compact a reviewed Gen12 policy into ordinary stand-alone Python 3.12 source.

Assumes stable imports and builtins, no reflection, one entry point and private
Motion objects. The build tool does not execute its input. Review all new uses
of Motion attributes before using it on other versions of the program.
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
import token
import tokenize

if __package__:
    from . import shorten as lexical
else:
    import shorten as lexical

FIXED = set(keyword.kwlist) | set(vars(builtins)) | {'policy'}
IMPORTS = (ast.Import, ast.ImportFrom)
DEFS = (ast.ClassDef, ast.FunctionDef)
DYNAMIC = set('dir eval exec globals locals vars getattr setattr hasattr help delattr type super'.split())
PREFIX = 'GEN12_BIND_'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def spellings(taken):
    used = FIXED | set(taken)
    for n in (1, 2, 3):
        for letters in itertools.product(string.ascii_letters + '_', repeat=n):
            name = ''.join(letters)
            if name not in used and not name.startswith('__'):
                yield name


def symbols(tree, include_root=True):
    for n in ast.walk(tree):
        if n is tree and not include_root:
            continue
        if isinstance(n, ast.Name):
            yield n, 'id'
        elif isinstance(n, ast.arg):
            yield n, 'arg'
        elif isinstance(n, DEFS):
            yield n, 'name'


def validate(tree):
    """Reject constructs outside the policy's supported lexical subset."""
    for n in ast.walk(tree):
        require(not isinstance(n, (ast.Nonlocal, ast.Global, ast.AsyncFunctionDef,
                                   ast.JoinedStr, ast.Match, ast.TypeAlias, ast.Delete,
                                   ast.AnnAssign, ast.With)), type(n).__name__)
        if isinstance(n, DEFS):
            require(not n.decorator_list and not n.type_params, 'decorated definition')
        if isinstance(n, ast.ClassDef):
            require(n in tree.body and n.name == 'Motion' and not n.bases and not n.keywords
                    and all(isinstance(f, ast.FunctionDef) for f in n.body), 'unexpected class')
        if isinstance(n, IMPORTS):
            require(n in tree.body, 'local import')
            if isinstance(n, ast.Import):
                require(all(a.name in {'numpy', 'cv2'} for a in n.names), 'module')
            else:
                require(n.level == 0 and n.module == 'math'
                        and all(a.name != '*' for a in n.names), 'math import')
        if isinstance(n, ast.ExceptHandler):
            require(n.name is None, 'named exception')
        if isinstance(n, ast.keyword):
            require(n.arg is not None, 'dynamic keywords')
        if isinstance(n, ast.arg):
            require(n.annotation is None, 'annotation')
        if isinstance(n, ast.FunctionDef):
            require(n.returns is None and not n.args.kwarg, 'signature')
        if isinstance(n, ast.Attribute):
            require(not n.attr.startswith('__'), 'dunder lookup')
        if isinstance(n, ast.Name):
            require(n.id not in DYNAMIC and not n.id.startswith('__'), 'reflection')
    for n, field in symbols(tree):
        name = getattr(n, field)
        require(name.isascii() and not name.startswith(PREFIX), 'reserved identifier')
    require(sum(isinstance(f, ast.FunctionDef) and f.name == 'policy' for f in tree.body) == 1,
            'missing or duplicate entry point')


def bindings(tree):
    imports = {}
    module = set()
    for stmt in tree.body:
        if isinstance(stmt, IMPORTS):
            for a in stmt.names:
                imports[a.asname or a.name] = a.name
        elif isinstance(stmt, DEFS):
            module.add(stmt.name)
        else:
            require(isinstance(stmt, ast.Assign), 'top level')
            for n in ast.walk(stmt):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                    module.add(n.id)
    bound = {getattr(n, field) for n, field in symbols(tree)
             if not isinstance(n, ast.Name) or not isinstance(n.ctx, ast.Load)}
    require(not bound.intersection(imports.keys() | vars(builtins).keys()), 'rebound import or builtin')
    return imports, module


def motion_members(tree):
    """Only shorten attributes of the reviewed, program-internal motion class."""
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        attrs = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute)]
        keys = {f.name for f in cls.body if not f.name.startswith('__')}
        keys.update(n.attr for n in ast.walk(cls) if isinstance(n, ast.Attribute)
                    and isinstance(n.value, ast.Name) and n.value.id == 'self'
                    and isinstance(n.ctx, ast.Store))
        for n in attrs:
            if n.attr in keys:
                require(isinstance(n.value, ast.Name) and n.value.id in {'m', 'self', 'trial', 'reserve'},
                        'unreviewed motion receiver')
        return sorted(keys)
    return []


def plan_members(tree, keys):
    # A class body looks up earlier methods before module names in the default
    # values of later methods. Reserve these names in the class namespace.
    taken = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} - set(keys)
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            for f in cls.body:
                taken.update(n.id for n in ast.walk(f.args) if isinstance(n, ast.Name))
    return dict(zip(keys, spellings(taken)))


def library_path(n, libs):
    if isinstance(n, ast.Name):
        return n.id if n.id in libs else ''
    if isinstance(n, ast.Attribute):
        path = library_path(n.value, libs)
        if path:
            return path + '.' + n.attr
    return ''


def negative(n):
    return (isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub)
            and isinstance(n.operand, ast.Constant) and type(n.operand.value) in (int, float))


class Library(ast.NodeTransformer):
    """Bind frequent lookups such as np.linalg.norm once, at module import."""
    def __init__(self, tree, imports):
        libs = {k for k, v in imports.items() if v in {'numpy', 'cv2'}}
        counts = Counter()
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and n.id in vars(builtins):
                counts[n.id] += 1
            elif negative(n):
                counts['-' + repr(n.operand.value)] += 1
            elif isinstance(n, ast.Constant) and (n.value is None or isinstance(n.value, (int, float))):
                counts[repr(n.value)] += 1
            elif isinstance(n, ast.Attribute) and (key := library_path(n, libs)):
                require(isinstance(n.ctx, ast.Load), 'library mutation')
                counts[key] += 1
        candidates = []
        for key, count in sorted(counts.items()):
            size = len(key) if '.' not in key else 1 + len(key[key.index('.'):])
            if key[0].isdigit() or key[0] == '-':
                size = len(numbers(key.lstrip('-'))) + key.startswith('-')
            if (size - min(2, size)) * count > size + 4 or size >= 2 and count >= 23:
                candidates.append(key)
        self.libs = libs
        self.aliases = {key: PREFIX + str(i) for i, key in enumerate(candidates)}

    def visit_UnaryOp(self, node):
        if negative(node):
            key = '-' + repr(node.operand.value)
            if key in self.aliases:
                return ast.Name(id=self.aliases[key], ctx=ast.Load())
        return self.generic_visit(node)

    def visit_Constant(self, node):
        if (node.value is None or isinstance(node.value, (int, float))) and repr(node.value) in self.aliases:
            return ast.Name(id=self.aliases[repr(node.value)], ctx=ast.Load())
        return node

    def visit_Attribute(self, node):
        key = library_path(node, self.libs)
        if key in self.aliases:
            return ast.Name(id=self.aliases[key], ctx=ast.Load())
        return self.generic_visit(node)

    def visit_Name(self, node):
        node.id = self.aliases.get(node.id, node.id)
        return node

    def bind(self, tree):
        self.visit(tree)
        imports = [n for n in tree.body if isinstance(n, IMPORTS)]
        remain = [n for n in tree.body if not isinstance(n, IMPORTS)]
        active = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.aliases = {k: v for k, v in self.aliases.items() if v in active}
        additions = [ast.parse(v + '=' + k).body[0] for k, v in self.aliases.items()]
        tree.body = imports + additions + remain


class Methods(ast.NodeTransformer):
    """Abbreviate calls on the policy's built-in lists and NumPy arrays.

    These receiver attribute lookups have no side effects. Use only positional
    calls, retain evaluation of the receiver and arguments in left-to-right order
    and dispatch to the same bound method on the actual receiver.
    """
    allowed = set('append extend min max mean sum astype transpose clip copy argsort argmax'.split())

    def __init__(self, tree, namespaces):
        self.namespaces = set(namespaces)
        counts = Counter(self.pattern(n) for n in ast.walk(tree) if isinstance(n, ast.Call))
        self.defs = {}
        for name in sorted(self.allowed):
            variants = {k: v for (method, k), v in counts.items() if method == name}
            if not variants:
                continue
            arg = '*b' if len(variants) > 1 else ','.join('bcd'[:next(iter(variants))])
            body = 'lambda a' + (','+arg if arg else '') + ':a.' + name + '(' + arg + ')'
            saved = sum(n*(len(name) + (1 if not k else 0) - 2) for k, n in variants.items())
            if saved > len(body)+4:
                self.defs[name] = body

    def pattern(self, node):
        f = node.func
        if (isinstance(f, ast.Attribute) and f.attr in self.allowed and not node.keywords
                and not library_path(f, self.namespaces) and len(node.args) <= 3
                and not any(isinstance(a, ast.Starred) for a in node.args)):
            return f.attr, len(node.args)
        return '', 0

    def visit_Call(self, node):
        name, _ = self.pattern(node)
        self.generic_visit(node)
        if name in self.defs:
            node.args.insert(0, node.func.value)
            node.func = ast.Name(id=PREFIX + name, ctx=ast.Load())
        return node

    def bind(self, tree, module):
        self.visit(tree)
        definitions = []
        for name, body in self.defs.items():
            key = PREFIX + name
            module.add(key)
            definitions.append(ast.parse(key + '=' + body).body[0])
        index = sum(isinstance(n, IMPORTS) for n in tree.body)
        tree.body[index:index] = definitions




def members(tree, names):
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for f in node.body:
                f.name = names.get(f.name, f.name)
        if isinstance(node, ast.Attribute):
            node.attr = names.get(node.attr, node.attr)


def identifiers(stmt):
    direct = set(stmt.body) if isinstance(stmt, ast.ClassDef) else set()
    # Method names belong to the attribute namespace.
    return [(node, field) for node, field in symbols(stmt, False) if node not in direct]


def apply_names(entries, mapping):
    for node, field in entries:
        old = getattr(node, field)
        setattr(node, field, mapping.get(old, old))


def inverse(mapping):
    require(len(set(mapping.values())) == len(mapping), 'identifier collision')
    return {v: k for k, v in mapping.items()}


def rank(counts, taken):
    return dict(zip(sorted(counts, key=lambda k: (-counts[k], k)), spellings(taken)))


def call_sites(tree, imports):
    """Tie each direct internal keyword to its declaration or keep its name."""
    targets = {n.name: (i, n) for i, n in enumerate(tree.body) if isinstance(n, ast.FunctionDef)}
    for node, field in symbols(tree):
        if node in tree.body or isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            continue
        targets.pop(getattr(node, field), None)
    targets.pop('policy', None)
    methods = {f.name: (i, f) for i, cls in enumerate(tree.body) if isinstance(cls, ast.ClassDef)
               for f in cls.body}
    fixed, owners = set(), {}
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not call.keywords:
            continue
        f = call.func
        if isinstance(f, ast.Attribute) and library_path(f, set(imports)):
            continue
        target = targets.get(f.id) if isinstance(f, ast.Name) else (
            methods.get(f.attr) if isinstance(f, ast.Attribute) else None)
        for item in call.keywords:
            if target and item.arg in {p.arg for p in target[1].args.args + target[1].args.kwonlyargs}:
                owners[item] = target[0]
            else:
                fixed.add(item.arg)
    return fixed, [owners.get(n) for n in ast.walk(tree) if isinstance(n, ast.keyword)]


def relabel(tree, sites, blocks, reverse=False):
    keywords = [n for n in ast.walk(tree) if isinstance(n, ast.keyword)]
    for item, site in zip(keywords, sites, strict=True):
        if site is not None:
            block = blocks[site]
            item.arg = (inverse(block) if reverse else block)[item.arg]


def rename(tree, imports, module):
    """One injective substitution per outer definition.

    If an inner function or comprehension shadows a name, both bindings use the
    same spelling. References to module names in the entire subtree retain their
    module spelling. Protect keyword arguments and the entry point signature.
    """
    keywords, sites = call_sites(tree, imports)
    protected = {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg) and n.arg in keywords}
    for f in tree.body:
        if isinstance(f, ast.FunctionDef) and f.name == 'policy':
            protected.update(a.arg for a in ast.walk(f.args) if isinstance(a, ast.arg))
    counts = Counter(getattr(n, field) for n, field in symbols(tree))
    module.update(imports)
    keep = FIXED | protected
    for k, v in imports.items():
        if k == v and counts[k] * (len(k)-1) <= 6:
            keep.add(k)
    names = rank({k: counts[k] for k in module - keep}, keep)
    for k in module - names.keys():
        names[k] = k
    inverse(names)
    blocks = {}
    for i, stmt in enumerate(tree.body):
        if isinstance(stmt, IMPORTS):
            for a in stmt.names:
                new = names[a.asname or a.name]
                a.asname = new if new != a.name else None
        elif isinstance(stmt, DEFS):
            stmt.name = names[stmt.name]
            seq = identifiers(stmt)
            freq = Counter(getattr(n, field) for n, field in seq)
            fixed = {n.arg for n in ast.walk(stmt) if isinstance(n, ast.arg) and n.arg in protected}
            pinned = {k: names.get(k, k) for k in freq if k in names or k in FIXED or k in fixed}
            local = rank({k: v for k, v in freq.items() if k not in pinned}, pinned.values())
            blocks[i] = pinned | local
            inverse(blocks[i])
            apply_names(seq, blocks[i])
        elif isinstance(stmt.value, ast.Lambda):
            require(all(isinstance(a, ast.Name) and a.id.startswith(PREFIX) for a in stmt.targets),
                    'unrecognized module lambda')
            apply_names(((a, 'id') for a in stmt.targets), names)
        else:
            apply_names(symbols(stmt), names)
    relabel(tree, sites, blocks)
    return names, blocks, sites


def check_names(tree, attrs, names, blocks, sites, before):
    relabel(tree, sites, blocks, True)
    for i, stmt in enumerate(tree.body):
        back = inverse(names)
        if isinstance(stmt, IMPORTS):
            for a in stmt.names:
                old = back[a.asname or a.name]
                a.asname = old if old != a.name else None
        elif isinstance(stmt, DEFS):
            stmt.name = back[stmt.name]
            apply_names(identifiers(stmt), inverse(blocks[i]))
        elif isinstance(stmt.value, ast.Lambda):
            apply_names(((a, 'id') for a in stmt.targets), back)
        else:
            apply_names(symbols(stmt), back)
    members(tree, inverse(attrs))
    require(ast.dump(tree) == before, 'name substitution changed the syntax tree')
    return tree


def numbers(literal):
    if not any(k in literal.lower() for k in '.e') or literal.endswith('j'):
        return literal
    value = float(literal)
    options = {literal, repr(value)}
    for s in list(options):
        if s.startswith('0.'):
            options.add(s[1:])
        if s.endswith('.0'):
            options.add(s[:-1])
        options.add(s.replace('e-0', 'e-').replace('e+', 'e'))
    return min((x for x in options if float(x) == value), key=lambda x: (len(x), x))


def bare(tree):
    """Pairs of parentheses forbidden to disappear in general, optional here."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            yield from n.targets
            yield n.value
        elif isinstance(n, (ast.Return, ast.Yield)):
            yield n.value
        elif isinstance(n, (ast.For, ast.comprehension)):
            yield n.target
            if isinstance(n, ast.For):
                yield n.iter


def punctuation(source):
    tree = ast.parse(source)
    edits = []
    lines = source.splitlines()
    for n in bare(tree):
        if (isinstance(n, ast.Tuple) and n.elts
                and lines[n.lineno - 1].encode()[n.col_offset:n.col_offset+1] == b'('
                and n.col_offset < n.elts[0].col_offset):
            edits.extend([(n.lineno, n.col_offset, n.lineno, n.col_offset + 1, ''),
                          (n.end_lineno, n.end_col_offset - 1, n.end_lineno, n.end_col_offset, '')])
    for n in ast.walk(tree):
        if isinstance(n, ast.BoolOp):
            for part in n.values:
                # A comparison, unary expression or conjunction already binds
                # more tightly than the enclosing operator.
                if (isinstance(part, (ast.Compare, ast.UnaryOp))
                        or isinstance(part, ast.BoolOp) and isinstance(n.op, ast.Or)
                        and isinstance(part.op, ast.And)):
                    line = lines[part.lineno-1].encode()
                    left, right = part.col_offset-1, part.end_col_offset
                    if left >= 0 and line[left:left+1] == b'(' and line[right:right+1] == b')':
                        edits.extend([(part.lineno, left, part.lineno, left+1, ''),
                                      (part.lineno, right, part.lineno, right+1, '')])
        if isinstance(n, ast.Call) and not n.keywords and len(n.args) == 1 and isinstance(n.args[0], ast.GeneratorExp):
            # ast.unparse puts parentheses around both the argument and the call.
            arg = n.args[0]
            if arg.col_offset > n.func.end_col_offset:
                edits.extend([(arg.lineno, arg.col_offset, arg.lineno, arg.col_offset+1, ''),
                              (arg.end_lineno, arg.end_col_offset-1, arg.end_lineno, arg.end_col_offset, '')])
        if isinstance(n, ast.Assign) and isinstance(n.value, (ast.Yield, ast.YieldFrom)):
            arg = n.value
            if arg.col_offset and lines[n.lineno-1][arg.col_offset-1] == '(':
                edits.extend([(arg.lineno, arg.col_offset-1, arg.lineno, arg.col_offset, ''),
                              (arg.end_lineno, arg.end_col_offset, arg.end_lineno, arg.end_col_offset+1, '')])
    for part in tokenize.generate_tokens(io.StringIO(source).readline):
        if part.type == token.NUMBER:
            small = numbers(part.string)
            if small != part.string:
                edits.append((*part.start, *part.end, small))
    return lexical.verify(tree, lexical.replace(source, edits))


def pack(source, width=900):
    """Join consecutive simple rows and single-row suites, keeping compound suites separate."""
    tree = ast.parse(source)
    lines = source.splitlines()
    first = {(n.lineno, n.col_offset) for n in ast.walk(tree)
             if isinstance(n, ast.stmt) and not hasattr(n, 'body')}
    packed = []
    for number, line in enumerate(lines, 1):
        text = line.lstrip(' ')
        d = len(line) - len(text)
        simple = (number, d) in first
        if simple and packed and packed[-1][:2] == (d, True) and len(packed[-1][2])+len(text) < width:
            text = packed.pop()[2] + ';' + text
        packed.append((d, simple, text))
    out = []
    for i, (d, simple, text) in enumerate(packed):
        if (d and simple and out and out[-1].endswith(':') and packed[i-1][0] == d-1
                and (i+1 == len(packed) or packed[i+1][0] < d)):
            out[-1] += text
        else:
            out.append(' '*d + text)
    return lexical.verify(tree, '\n'.join(out)+'\n')


def prepared(tree):
    """Canonical inputs for the inverse check. Standard imports are pure here."""
    packages = [a for n in tree.body if isinstance(n, ast.Import) for a in n.names]
    functions = [a for n in tree.body if isinstance(n, ast.ImportFrom) for a in n.names]
    require(len({a.asname or a.name for a in packages + functions}) == len(packages + functions),
            'repeated import')
    imports = []
    if functions:
        imports.append(ast.ImportFrom(module='math', names=functions, level=0))
    if packages:
        imports.append(ast.Import(names=packages))
    tree.body = imports + [n for n in tree.body if not isinstance(n, IMPORTS)]
    for n in ast.walk(tree):
        if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and n.value.value is None:
            n.value = None
    return tree


class Restore(ast.NodeTransformer):
    """Expand module abbreviations and check them against the input expression tree."""
    def __init__(self, library, methods):
        self.aliases = {v: k for k, v in library.items()}
        self.methods = {PREFIX + k: k for k in methods}
        self.expected = self.aliases | {PREFIX + k: v for k, v in methods.items()}

    def visit_Module(self, node):
        original = []
        for stmt in node.body:
            if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id in self.expected):
                expected = self.expected.pop(stmt.targets[0].id)
                require(ast.dump(stmt.value) == ast.dump(ast.parse(expected, mode='eval').body),
                        'different abbreviation')
            else:
                original.append(stmt)
        require(not self.expected, 'missing abbreviation')
        node.body = original
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in self.aliases:
            require(isinstance(node.ctx, ast.Load), 'alias rebound')
            return ast.parse(self.aliases[node.id], mode='eval').body
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in self.methods:
            node.func = ast.Attribute(value=node.args.pop(0), attr=self.methods[node.func.id], ctx=ast.Load())
        return node


def shorten(source):
    compile(source, '<input>', 'exec')
    tree = ast.parse(lexical.strip_docs(source))
    validate(tree)
    original = ast.dump(prepared(tree))
    imports, module = bindings(tree)
    attrs = motion_members(tree)
    library = Library(tree, imports)
    library.bind(tree)
    module.update(library.aliases.values())
    methods = Methods(tree, imports)
    methods.bind(tree, module)
    before = ast.dump(tree)
    names, blocks, sites = rename(tree, imports, module)
    attrs = plan_members(tree, attrs)
    members(tree, attrs)
    rendered = ast.unparse(ast.fix_missing_locations(tree))
    lexical.verify(tree, rendered)
    result = pack(lexical.compact_tokens(punctuation(rendered)))
    lexical.verify(tree, result)
    checked = check_names(ast.parse(result), attrs, names, blocks, sites, before)
    rebuilt = Restore(library.aliases, methods.defs).visit(checked)
    require(ast.dump(rebuilt) == original, 'expanded syntax tree mismatch')
    sizes = {'source': len(source.encode()), 'output': len(result.encode())}
    return result, dict(bytes=sizes, members=attrs, methods=methods.defs, library=library.aliases, module=names, blocks=blocks, keyword_sites=sites)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--map-file', type=Path)
    args = parser.parse_args()
    files = [p for p in (args.input, args.output, args.map_file) if p is not None]
    for a, b in itertools.combinations(files, 2):
        if a.resolve() == b.resolve() or a.exists() and b.exists() and a.samefile(b):
            parser.error('input, output and optional map must be distinct')
    program, info = shorten(args.input.read_bytes().decode())
    args.output.write_bytes(program.encode())
    if args.map_file:
        args.map_file.write_text(json.dumps(info, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    print(json.dumps(info['bytes']))
