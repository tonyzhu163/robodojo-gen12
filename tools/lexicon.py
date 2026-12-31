"""Offline build and canonical AST inverse for Gen12, beyond spelling.shorten."""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import warnings
import tight as t
from tight import require
import spelling
import fixed_symbols as enums
import local_names as slots
import path_names as prefixes
import parens as punct

STRICT='ESPR'
EXPRESSIONS=STRICT+'L'

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def size(text):
    return len(text.encode())

def dump(tree):
    return ast.dump(tree,include_attributes=False)

def restore(result,info):
    """Recover the canonical tree using only the output and the external map."""
    check_order(info['passes'])
    require(sha(result)==info['output_sha256'],'wrong output digest')
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        compile(result,'<lexicon>','exec')
        tree=ast.parse(result)
    if 'L' in info['passes']:
        import expressions
        tree=expressions.undo(tree,info['expressions'])
    if 'P' in info['passes']:tree=prefixes.undo(tree,info['base'],info['prefixes'])
    if 'S' in info['passes']:tree=slots.undo(tree,info['slots'])
    require(sha(dump(tree))==info['base_tree_sha256'],'not original CPGB syntax')
    unparsed=ast.unparse(ast.fix_missing_locations(tree))
    require(dump(ast.parse(unparsed))==dump(tree),'AST transport changed syntax')
    tree=spelling.restore(unparsed,info['base'])
    if 'E' in info['passes']:tree=enums.unpin(tree,info['enums'])
    require(sha(dump(tree))==info['canonical_sha256'],'unrestored syntax')
    return tree

def verify(source,result,info):
    require(sha(source)==info['source_sha256'],'wrong input digest')
    require(dump(restore(result,info))==dump(enums.canonical(source)),'source AST differs')
    return True

def progress(info,name,text):
    info['sizes'][name]=size(text)

def check_order(passes):
    require(isinstance(passes,str) and (passes==EXPRESSIONS or
            passes==''.join(x for x in STRICT if x in passes)),'bad pass order')

def pipeline(source,passes=STRICT):
    check_order(passes)
    orig=enums.canonical(source)
    info={'source_sha256':sha(source),'canonical_sha256':sha(dump(orig)),'passes':passes,'sizes':{}}
    frozen=source
    if 'E' in passes:frozen,info['enums']=enums.pin(source)
    result,info['base']=spelling.shorten(frozen)
    info['base_tree_sha256']=sha(dump(ast.parse(result)))
    progress(info,'CPGB after enum substitution' if 'E' in passes else 'CPGB',result)
    if 'S' in passes:
        result,info['slots']=slots.squeeze(result)
        progress(info,'fast locals',result)
    if 'P' in passes:
        result,info['prefixes']=prefixes.shorten(result,info['base'])
        progress(info,'path prefixes',result)
    if 'R' in passes:
        result,info['parenthesis_pairs']=punct.shorten(result)
        progress(info,'parentheses',result)
    if passes==EXPRESSIONS:
        import expressions
        result,info['expressions']=expressions.shorten(result)
        progress(info,'private functions',result)
    info['output_sha256']=sha(result)
    verify(source,result,json.loads(json.dumps(info)))
    return result,info,frozen

def shorten(source,passes=STRICT):
    result,info,_=pipeline(source,passes)
    return result,info


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--map-file",type=Path)
    parser.add_argument("--passes",default=STRICT,help="E OpenCV symbols, S local names, P import aliases, R parentheses. ESPRL also spells private single returns as lambdas")
    args=parser.parse_args()
    files=[args.source,args.output]+([args.map_file] if args.map_file else [])
    if not spelling.distinct(files):
        parser.error("source, output and optional map must be distinct")
    output,info=shorten(args.source.read_text(encoding='utf-8'),args.passes)
    args.output.write_bytes(output.encode('utf-8'))
    if args.map_file:
        # The output may have just created a previously absent alias
        # of the map on a case-insensitive or normalizing filesystem.
        if not spelling.distinct(files):
            parser.error("map aliases the output")
        args.map_file.write_text(json.dumps(info,sort_keys=True,indent=2)+"\n",encoding='utf-8')
    print(json.dumps(dict(output=size(output),sha256=info["output_sha256"],sizes=info["sizes"])))

if __name__=='__main__':
    main()
