#!/usr/bin/env bash
# dataset task checkpoint robot action-type seed simulator-gpu simulator-env info port [host]
set -euo pipefail
cd "$(dirname "$0")"
root=$(cd ../../.. && pwd)
utils="$root/XPolicyLab/utils"
[[ $# == 10 || $# == 11 ]] || exit 2
[[ "$4" == arx_x5 && "$5" == joint ]] || exit 2
if [[ "$8" == current ]]; then
    # Already inside the official Isaac Sim environment.
    exec bash "$root/scripts/eval_policy.sh" --root_dir "$root" --task_name "$2" \
        --env_cfg_type "$4" --device_id "$7" --policy_name RGBCode --port "${10}" \
        --host "${11:-localhost}" --protocol ws --additional_info "$9" --seed "$6"
fi
exec bash "$utils/setup_env_client.sh" "$utils" "$PWD/deploy.yml" "$8" "${10}" \
    "$1" "$2" "$4" RGBCode "$9" "$root" "$6" "$7" "${11:-localhost}" ws
