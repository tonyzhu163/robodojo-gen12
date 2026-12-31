"""Verify a compact policy on the original private clean Seed-0 replay corpus.

    unset PYTHONPYCACHEPREFIX RGB_TRACE
    uv run --frozen python -B tools/checkpoint.py runs

After updating the freeze, compare the new pair and regenerate the summary.
Use a fresh comparison name for each candidate, relative to the runs directory.
Only aggregate evidence leaves the private archive.

    source=reference/final.py
    ab=continuation/comparisons/w03.json
    uv run --frozen python -B tools/corpus.py runs "$source" official/RGBCode/policy.py \\
        --partial gen12-obs-p1 --partial g12c-relay-b --partial g12c-tools-d \\
        --empty g12c-plunge-a --workers 4 > "runs/$ab"
    uv run --frozen python -B tools/checkpoint.py runs --write --source "$source" --comparison "$ab"

"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import lexicon
import replay
import report
import spelling
import tight

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'tests'), str(root/'official')]
import package_policy
import test_streams


def checkpoint(archive, source, comparison):
    for path in (source, comparison):
        replay.require(not path.is_absolute() and '..' not in path.parts, 'expected relative path')
    readable = replay.regular(root/source)
    compact = replay.regular(root/'official/RGBCode/policy.py')
    if source == Path('reference/final.py'):
        result, _ = lexicon.shorten(readable.decode(), lexicon.EXPRESSIONS)
    else:
        builder = spelling if source == Path('reference/shared.py') else tight
        result, _ = builder.shorten(readable.decode())
    replay.require(result.encode() == compact, 'compact build differs')
    with TemporaryDirectory() as tmp:
        pin = package_policy.build(Path(tmp)/'RGBCode')
    replay.require(pin == replay.parse(replay.regular(root/'official/freeze.json')), 'stale freeze')
    raw = replay.regular(archive/comparison)
    proof = replay.parse(raw)
    pair = report.comparison(proof)
    historical = replay.parse(replay.regular(root/'docs/interleave.json'))
    replay.require(pair['policy_sha256'] == [sha256(v).hexdigest() for v in (readable, compact)],
                   'different source pair')
    replay.require(pair['corpus_sha256'] == historical['corpus_sha256']
                   and pair['total'] == historical['recordings'], 'different clean corpus')
    replay.require(pair['different'] == 0, 'isolated outputs differ')
    summary = test_streams.run(archive, proof)
    replay.require([summary['command_sha256']]*2 == pair['command_sha256']
                   and [summary['rows']]*2 == pair['rows']
                   and summary['calls'] == pair['compared_calls'], 'adapter outputs differ')
    del pair['per_task']
    return dict(source=str(source), source_bytes=len(readable), policy_bytes=len(compact),
                comparison=str(comparison), comparison_sha256=sha256(raw).hexdigest(),
                parity=pair, interleave=summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--write', action='store_true', help='replace docs/checkpoint.json')
    parser.add_argument('--source', type=Path)
    parser.add_argument('--comparison', type=Path)
    args = parser.parse_args()
    target = root/'docs/checkpoint.json'
    if args.write:
        if not args.source or not args.comparison:
            parser.error('--write requires --source and --comparison')
        data = checkpoint(args.archive, args.source, args.comparison)
        target.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n', encoding='utf-8')
    else:
        if args.source or args.comparison:
            parser.error('--source and --comparison require --write')
        saved = replay.parse(replay.regular(target))
        data = checkpoint(args.archive, Path(saved['source']), Path(saved['comparison']))
        replay.require(saved == data, 'checkpoint evidence differs')
    print(json.dumps(data['interleave'], sort_keys=True, indent=2))
