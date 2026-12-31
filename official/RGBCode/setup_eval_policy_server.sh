#!/usr/bin/env bash
# dataset task checkpoint robot action-type seed policy-gpu policy-env port [bind-host]
set -euo pipefail
cd "$(dirname "$0")"
root=$(cd ../../.. && pwd)
[[ $# == 9 || $# == 10 ]] || exit 2
[[ "$4" == arx_x5 && "$5" == joint && "$8" == uv ]] || exit 2
export PYTHONPATH="$root:$root/XPolicyLab"
export PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
uv run --frozen --no-sync python -B verify.py "$3"
exec uv run --frozen --no-sync python -B -m client_server.ws.model_server \
  --config-path deploy.yml --host "${10:-127.0.0.1}" --port "$9"
