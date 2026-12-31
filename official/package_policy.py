"""Create a self-contained policy folder for a fresh official RoboDojo checkout."""
import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from RGBCode.verify import fingerprint

HERE = Path(__file__).resolve().parent
PIN = HERE / "freeze.json"


def build(folder):
    folder.mkdir()
    for source in sorted((HERE / "RGBCode").iterdir()):
        if source.suffix in {".py", ".sh", ".md", ".yml"}:
            shutil.copy2(source, folder / source.name)
    for name in (".python-version", "pyproject.toml", "uv.lock"):
        shutil.copy2(HERE.parent / name, folder / name)
    pin = fingerprint(folder)
    extras = {p.name for p in folder.iterdir()} - set(pin["files"]) - {"README.md"}
    if extras:
        raise SystemExit(f"unregistered files in policy package: {sorted(extras)}")
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true", help="write a new, reviewable checkpoint manifest")
    mode.add_argument("--check", action="store_true", help="verify source and dependency hashes")
    mode.add_argument("--dojo", type=Path, help="fresh RoboDojo checkout for evaluation")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / "RGBCode"
        pin = build(folder)
        if args.freeze:
            PIN.write_text(json.dumps(pin, sort_keys=True, indent=2) + "\n")
        elif pin != json.loads(PIN.read_bytes()):
            raise SystemExit("policy, adapter or dependency files have changed since freeze")
        if args.dojo:
            root = args.dojo.resolve()
            for path in ("scripts/robodojo.sh", "XPolicyLab/model_template.py", "XPolicyLab/policy"):
                if not (root / path).exists():
                    raise SystemExit(f"missing {path}")
            dest = root / "XPolicyLab/policy/RGBCode"
            if dest.exists() or dest.is_symlink():
                raise SystemExit(f"refusing to overwrite {dest}")
            shutil.copy2(PIN, folder / "freeze.json")
            shutil.copytree(folder, dest)
            print(dest)
        print(pin["checkpoint"], pin["policy_bytes"], "policy bytes", pin["files"]["policy.py"])


if __name__ == "__main__":
    main()
