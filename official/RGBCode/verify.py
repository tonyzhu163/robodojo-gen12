"""Check the exact policy, runtime, transport, and dependency files before serving."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def fingerprint(root=ROOT):
    names = ("__init__.py", "policy.py", "deploy.py", "deploy.yml", "model.py", "verify.py",
             "eval.sh", "setup_eval_policy_server.sh", "setup_eval_env_client.sh", "install.sh",
             ".python-version", "pyproject.toml", "uv.lock")
    files = {p: sha256((root / p).read_bytes()).hexdigest() for p in names}
    return dict(files=files, policy_bytes=(root / "policy.py").stat().st_size,
                checkpoint="rgb-" + files["policy.py"][:16])


def verify(expected=None):
    pin = json.loads((ROOT / "freeze.json").read_bytes())
    if pin != fingerprint() or expected is not None and expected != pin["checkpoint"]:
        raise SystemExit("checkpoint name or file digest mismatch")
    return pin["checkpoint"]


if __name__ == "__main__":
    print(verify(*sys.argv[1:]))
