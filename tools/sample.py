"""Render a temporary RGB recorder for 1–3 lanes in a clean practice batch.

The launcher's split checks remain mandatory. Never use this for a
confirmation. Record a single group of one to three lanes. IDs 0..9 denote
the first batch and 10..19 the second batch of ten. The IDs are logging
positions, never policy inputs or claims about the evaluator layout ID.
"""
from argparse import ArgumentParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(lanes):
    lanes = tuple(sorted(lanes))
    if (not 1 <= len(lanes) <= 3 or len(lanes) != len(set(lanes)) or
            not all(type(i) is int and 0 <= i < 20 for i in lanes) or
            lanes[0]//10 != lanes[-1]//10):
        raise ValueError('choose one to three different recording lanes in 0..9 or 10..19')
    source = (ROOT / 'official/RGBCode/model.py').read_text()
    insert = source.index('        if lane not in self.logs:', source.index('    def log('))
    guard = f'''        if lane not in {lanes!r}:
            return
        if lane not in self.logs and any(Path(self.record).glob(f"{{lane}}-*")):
            return
'''
    if lanes[0] >= 10:
        guard = f"""        if lane + 10 not in {lanes!r}:
            return
        if lane not in self.logs:
            files = list(Path(self.record).glob(f"{{lane+10}}-*"))
            if not files:
                # An empty directory marks the first group. Do not save
                # any of its observations. Each task has a fresh root.
                mkdtemp(dir=self.record, prefix=f"{{lane+10}}-")
                self.logs[lane] = None
            elif len(files) == 1 and not any(files[0].iterdir()):
                self.logs[lane] = (files[0], 0)
            else:
                return
        if self.logs[lane] is None:
            return
"""
    source = source[:insert] + guard + source[insert:]
    compile(source, 'model.py', 'exec')
    return source


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('lanes', type=int, nargs='+')
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(ROOT):
        parser.error('use a fresh file in private scratch')
    code = build(args.lanes)
    with args.output.open('x', encoding='utf-8') as out:
        out.write(code)
