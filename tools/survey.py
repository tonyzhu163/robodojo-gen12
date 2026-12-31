"""Build a temporary one-image logger for a clean practice survey.

Usage: python -B tools/survey.py /path/in/private/scratch/model.py
Use the view probe that clears the arms in its first command. Keep these
pictures separate from full trajectories and never score with this logger.
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGGER = '''
    def log(self, lane, rgb, instruction, commands, end):
        call = self.logs.get(lane, 0)
        self.logs[lane] = call + 1
        if call != 1:
            return
        folder = Path(mkdtemp(dir=self.record, prefix=f"{lane}-"))
        if not cv2.imwrite(str(folder / "view.png"), rgb[:, :, ::-1]):
            raise OSError("RGB capture failed")
        data = dict(rgb="view.png", image=sha256(rgb.tobytes()).hexdigest(),
                    instruction=instruction, call=call)
        (folder / "view.json").write_text(json.dumps(data, sort_keys=True))
'''


def build():
    """Change only the body of the existing write-only observer."""
    model = (ROOT / "official/RGBCode/model.py").read_text()
    start = model.index("\n    def log(")
    stop = model.index("\n    def update_obs(", start)
    result = model[:start] + LOGGER + model[stop:]
    compile(result, "model.py", "exec")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output.resolve()
    if target.is_relative_to(ROOT):
        parser.error("choose a new output file outside the source tree")
    with target.open("x", encoding="utf-8") as output:
        output.write(build())
