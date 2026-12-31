"""Create a clean-suite success versus source-size table from audited history."""
import argparse
import csv
import json
from pathlib import Path

from trials import TASKS

FIELDS = ("trial", "phase", "commit_sha", "policy_sha256", "policy_bytes", "delta_bytes",
          "algorithmic_savings", "formatting_savings", "successes", "scheduled",
          "reported", "returned", "missing", "macro", "complete", "pareto")


def curve(records):
    comparable = None
    selected = []
    previous = None
    for row in records:
        if row["mode"] != "official-fast" or row["eval_num"] != 20 or set(row["bits"]) != set(TASKS.values()):
            continue
        if (row["seed"] != 0 or row["trace"] is not False or row["num_envs"] != 10 or
                row["num_envs_mode"] != "official" or row["scheduled"] != 240):
            raise ValueError("unverified suite configuration")
        panel = row["shared_runtime"], row["layout_sha256"]
        if comparable is None:
            comparable = panel
        if comparable != panel:
            raise ValueError("changed runtime or layout panel")
        complete = row["missing"] == 0 and all(j["status"] == "completed" for j in row["jobs"].values())
        phase = row["phase"]
        if phase not in ("expand", "algorithmic", "formatting", "repeat"):
            raise ValueError("undefined source change")
        delta = "" if previous is None else row["policy_bytes"] - previous["policy_bytes"]
        if phase in ("algorithmic", "formatting") and (previous is None or delta >= 0):
            raise ValueError("compression needs a smaller source than its predecessor")
        info = dict(row, complete=complete, delta_bytes=delta,
                    algorithmic_savings=-delta if phase == "algorithmic" else "",
                    formatting_savings=-delta if phase == "formatting" else "")
        selected.append(info)
        previous = row

    for p in selected:
        p["pareto"] = p["complete"] and not any(
            q["complete"] and q["policy_bytes"] <= p["policy_bytes"] and q["successes"] >= p["successes"]
            and (q["policy_bytes"] < p["policy_bytes"] or q["successes"] > p["successes"])
            for q in selected
        )
        yield {key: p[key] for key in FIELDS}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve() == args.trials.resolve():
        parser.error("choose a separate output")
    with args.trials.open() as f:
        rows = list(curve(map(json.loads, f)))
    with args.output.open("w", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
