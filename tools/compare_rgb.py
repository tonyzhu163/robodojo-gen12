"""Print an offline Seed-0 RGB comparison page. Save it directly inside RUNS.

    python -B tools/compare_rgb.py RUNS > RUNS/review.html

Only the original observation PNGs are displayed. Movie ordinals select
directories in sorted order and have no relationship to evaluator layout IDs.
"""
import argparse
import json
from pathlib import Path
import re
import sys

import replay


def timeline(calls, sidecar):
    steps = []
    count = 0
    for call in calls:
        steps.append(count)
        count += call["length"]
    logged = sidecar["commands_before_frame"]
    replay.require(logged == steps and all(type(s) is int for s in logged),
                   "movie timestamps disagree with camera calls")
    return steps


def take(root, movie, jobs, trials):
    # Reject untrusted path components before resolving any archive references.
    key, short, ordinal = movie.stem.rsplit("-", 2)
    replay.require(re.fullmatch(r"[a-zA-Z0-9_-]+", key)
                   and re.fullmatch(r"[a-zA-Z0-9_]+", short)
                   and re.fullmatch(r"0|[1-9][0-9]*", ordinal), "bad movie name")
    job = jobs[key]
    name = job["name"]
    replay.require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name), "bad job path")
    run = root / name
    meta, _ = replay.manifest(run)
    task, = [task for alias, task in zip(meta["keys"], meta["tasks"]) if alias == short]

    # Two jobs can use the same policy. Bind the score to the specific job.
    trial, = [t for t in trials if key in t["jobs"]]
    entry = trial["jobs"][key]
    total = int(meta["eval_num"])
    wins = trial["per_task"][task]
    replay.require(type(trial["seed"]) is int and trial["seed"] == 0
                   and task in entry["tasks"] and trial["trace"] is True
                   and entry["id"] == job["id"] and entry["name"] == name
                   and trial["commit_sha"] == job["sha"]
                   and re.fullmatch("[0-9a-f]{40}", job["sha"])
                   and trial["policy_sha256"] == meta["policy_sha256"]
                   and trial["policy_bytes"] == meta["policy_bytes"]
                   and trial["layout_sha256"][task] == meta["layouts"][task]["prefix_sha256"]
                   and int(trial["eval_num"]) == total == job["n"]
                   and type(wins) is int and 0 <= wins <= total
                   and wins == trial["bits"][task].count("1"), "trial mismatch")

    replay.require(not movie.is_symlink() and movie.is_file() and movie.stat().st_size,
                   "missing movie")
    sidecar = replay.parse(replay.regular(movie.with_suffix(".json")))
    traces = run / "traces"
    replay.require(not traces.is_symlink(), "linked traces")
    folders = replay.directory(traces / task)
    positions = job.get("lanes", range(total))
    replay.require(sorted(f.name.partition("-")[0] for f in folders) == sorted(map(str, positions)),
                   "recording directories disagree with job")
    folder = folders[int(ordinal)]
    match = re.fullmatch(r"(0|[1-9][0-9]*)-[A-Za-z0-9_-]+", folder.name)
    replay.require(match, "unrecognized recording directory")
    position = int(match[1])
    replay.require(position < total and position in positions,
                   "unexpected recording position")
    calls, _ = replay.records(folder)
    steps = timeline(calls, sidecar)
    for call in calls:
        replay.frame(folder, call)  # includes shape, symlink and RGB digest checks

    return dict(task=task, position=position, trial=trial["trial"], key=key,
                sha=job["sha"], policy=meta["policy_sha256"],
                bytes=meta["policy_bytes"], wins=wins, total=total,
                movie=movie.relative_to(root).as_posix(),
                folder=folder.relative_to(root).as_posix(), steps=steps,
                terminal=calls[-1]["end"])


def catalog(root):
    jobs = replay.parse(replay.regular(root / "jobs.json"))
    trials = [replay.parse(line) for line in replay.regular(root / "trials.jsonl").splitlines()]
    entries = []
    skipped = 0
    for movie in replay.directory(root / "movies"):
        if movie.suffix != ".mp4":
            continue
        try:
            entries.append(take(root, movie, jobs, trials))
        except (ValueError, KeyError, IndexError, TypeError, OSError, replay.cv2.error) as exc:
            print(f"Skipping {movie.name!r}: {exc}", file=sys.stderr)
            skipped += 1
    replay.require(entries, "no verified clean practice recordings")
    entries.sort(key=lambda entry: jobs[entry["key"]]["at"])
    return {"entries": entries, "skipped": skipped}


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Camera review · RoboDojo</title>
<style>
:root{color-scheme:dark;--paper:#10151b;--line:#303940;--dim:#a5b4c4;--a:#80e2d0;--b:#fbb778}
*{box-sizing:border-box}
body{margin:0;background:#090d11;color:#edf3f7;font:14px/1.5 system-ui,sans-serif}
main{max-width:1380px;margin:auto;padding:20px clamp(12px,3vw,40px) 32px}
h1{font-size:clamp(22px,3vw,32px);letter-spacing:-.045em;line-height:1.1;margin:6px 0 0}
h1 span{color:#9eb2c3;font-weight:400}
header,.row,.toolbar,.readout,.strip{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
header,.row,.readout{justify-content:space-between}
header{margin-bottom:20px}
.tag,label,.caption{color:var(--dim);font:600 11px/1.5 ui-monospace,monospace;text-transform:uppercase;letter-spacing:.08em}
.tag{color:var(--a)}
label{display:grid;gap:4px}
button,select,a{border-radius:7px;font:500 14px system-ui;letter-spacing:normal;text-transform:none}
button,select{padding:8px 10px;color:inherit;background:#1a222b;border:1px solid #394550;cursor:pointer;max-width:100%}
button:hover,select:hover{border-color:var(--a)}
select{color:#edf3f7}
:focus-visible{outline:2px solid var(--a);outline-offset:3px}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
p{margin:0;color:var(--dim)}
#panes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article,.transport{background:var(--paper);border:1px solid var(--line);border-radius:12px;overflow:hidden}
article{--accent:var(--a);border-top:2px solid var(--accent)}
article+article{--accent:var(--b)}
.row,.readout{padding:11px 14px;gap:8px}
.row label{flex:1;min-width:120px;max-width:100%}
.row select{width:100%}
.letter{color:var(--accent);font:600 22px ui-monospace,monospace}
b,output,code,.readout{font:500 13px/1.4 ui-monospace,monospace;font-variant-numeric:tabular-nums}
b{color:var(--accent);font-size:17px}
.score{text-align:right}
.score .caption{display:block}
.frame{display:grid;grid-template-columns:minmax(0,1fr);place-items:center;background:#050708;aspect-ratio:4/3}
img{width:100%;height:auto;display:block}
.readout{background:#0b1015;color:var(--accent)}
.meta{color:var(--dim);padding:10px 14px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.meta details{flex:1;min-width:190px}
summary{cursor:pointer}
code{overflow-wrap:anywhere}
.transport{padding:14px 16px;margin:16px 0}
.toolbar{gap:8px}
#play{background:var(--a);color:#102a26;font-weight:700;min-width:80px}
button:disabled{opacity:.45;cursor:default}
.strip{display:grid;grid-template-columns:auto 1fr auto;margin-top:12px;gap:12px}
input[type=range]{margin:0;width:100%;accent-color:var(--a);cursor:pointer;min-width:0}
output{color:#fff;font-size:17px}
#context{font-size:13px;color:#bdcad4}
#warning{color:var(--b)}
footer{font-size:13px;display:grid;gap:5px}
@media(max-width:760px){#panes{grid-template-columns:1fr}header{gap:16px}.transport{position:sticky;bottom:4px;box-shadow:0 -5px 22px #03070bb3}.toolbar{gap:5px}button,select{font-size:13px;padding:7px}.strip{margin-top:6px}.transport{padding:10px}.transport .row{padding:0}.toolbar label{flex:auto;min-width:110px}}
</style>
</head>
<body>
<main>
<header>
  <div><div class="tag">RoboDojo &nbsp; / &nbsp; Seed 0 &nbsp; · &nbsp; Clean practice</div>
    <h1>Camera review <span>· RGB</span></h1></div>
  <div class="toolbar">
    <label>Task<select id="task"></select></label>
    <label>Recording position<select id="position"></select></label>
  </div>
</header>
<noscript>This local report needs JavaScript to select camera observations.</noscript>
<div id="panes"></div>
<template id="pane">
  <article>
    <div class="row">
      <span class="letter"></span><label>Trial<select></select></label>
      <div class="score"><span class="caption">Task wins</span><b></b></div>
    </div>
    <div class="frame"><img width="640" height="480" alt="Recorded camera view"></div>
    <div class="readout"><span class="call"></span><span class="step"></span></div>
    <div class="meta">
      <details><summary></summary><code></code></details>
      <a class="png" target="_blank" rel="noopener">Original PNG ↗</a>
      <a class="mp4" target="_blank" rel="noopener">MP4 ↗</a>
    </div>
  </article>
</template>
<section class="transport" aria-label="Command timeline">
  <div class="row" style="padding:0">
    <div class="toolbar">
      <button id="prev" aria-label="Previous camera call">‹ Prev</button>
      <button id="play">Play</button>
      <button id="next" aria-label="Next camera call">Next ›</button>
      <select id="rate" aria-label="Playback speed in commands per second">
        <option value="30">30 cmd/s</option><option value="90" selected>90 cmd/s</option>
        <option value="180">180 cmd/s</option><option value="300">300 cmd/s</option>
      </select>
    </div>
    <output id="count" for="cursor"></output>
  </div>
  <div class="strip"><code>0</code><input id="cursor" type="range" min="0" step="1" value="0" aria-label="Commands elapsed"><code id="end"></code></div>
</section>
<footer>
  <p id="context"></p>
  <p>These are reused practice attempts. A recording position identifies a recorder slot. It does not identify an official layout or guarantee a matching scene. Task wins cover the full trial for that task.</p>
  <p>Historical camera calls play at the chosen command rate, independent of real time. Each pane holds the latest original image at or before the cursor. A partial recording lacks a terminal call.</p>
  <p id="warning" role="status"></p>
</footer>
</main>
<script type="application/json" id="archive">__ARCHIVE__</script>
<script>
"use strict";
function frameAt(steps, command) {
  let lo = 0, hi = steps.length;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (steps[mid] <= command) lo = mid;
    else hi = mid;
  }
  return lo;
}

function boundaries(pair) {
  return [...new Set(pair.flatMap(t => t.steps))].sort((a,b) => a - b);
}

function groupBy(items, key) {
  const result = new Map();
  for (const item of items) {
    if (!result.has(item[key])) result.set(item[key], []);
    result.get(item[key]).push(item);
  }
  return result;
}

const $ = id => document.getElementById(id);
const {entries, skipped} = JSON.parse($("archive").textContent);
const tasks = groupBy(entries, "task");
const task = $("task"), position = $("position"), cursor = $("cursor");
const panes = ["A", "B"].map(letter => {
  const panel = $("pane").content.firstElementChild.cloneNode(true);
  const get = selector => panel.querySelector(selector);
  get(".letter").textContent = letter;
  get("select").setAttribute("aria-label", "Trial " + letter);
  get("select").onchange = () => compare(false);
  $("panes").append(panel);
  return get;
});

let groups, pair, ticks, elapsed = 0, playing = false, lastTime, handle;

function stop() {
  playing = false;
  cancelAnimationFrame(handle);
  $("play").textContent = "Play";
}

function draw(value) {
  elapsed = Math.min(ticks.at(-1), Math.max(0, value));
  const step = Math.floor(elapsed);
  cursor.value = step;
  $("count").textContent = "Command " + step + " / " + cursor.max;
  $("prev").disabled = step === 0;
  $("next").disabled = step === ticks.at(-1);
  pair.forEach((item, side) => {
    const get = panes[side];
    const index = frameAt(item.steps, step);
    const url = item.folder + "/" + String(index).padStart(4, "0") + ".png";
    const image = get("img");
    if (image.getAttribute("src") === url) return;
    image.alt = item.trial + " · camera call " + (index+1);
    image.src = get(".png").href = url;
    const end = item.terminal ? " · terminal" : " · partial";
    get(".call").textContent = "Call " + (index+1) + " / " + item.steps.length +
      (index === item.steps.length-1 ? end : "");
    get(".step").textContent = "After " + item.steps[index] + " commands";
  });
  if (step === ticks.at(-1)) stop();
}

function compare(reset) {
  stop();
  const options = groups.get(Number(position.value));
  pair = panes.map(get => options[get("select").selectedIndex]);
  ticks = boundaries(pair);
  cursor.max = ticks.at(-1);
  $("end").textContent = cursor.max;
  $("play").disabled = cursor.disabled = ticks.length < 2;
  pair.forEach((item, side) => {
    const get = panes[side];
    get("b").textContent = item.wins + " / " + item.total;
    get(".mp4").href = item.movie;
    get("summary").textContent = item.sha.slice(0,10) + " · " +
      item.bytes.toLocaleString("en-US") + " bytes";
    get("code").textContent = "Commit " + item.sha + " · Policy SHA-256 " + item.policy;
    get("details").open = false;
  });
  const hint = pair[0] === pair[1] ? "Both panes show the same recording." :
    "A and B are aligned by command count.";
  $("context").textContent = entries.length + " recordings across " + tasks.size +
    " tasks · " + options.length + " available at this position. " + hint;
  draw(reset ? 0 : elapsed);
}

function choosePosition() {
  const items = groups.get(Number(position.value));
  panes.forEach((get, side) => {
    const select = get("select");
    select.replaceChildren(...items.map((item,i) =>
      new Option(item.trial + (item.terminal ? "" : " · partial"), String(i))));
    select.selectedIndex = side ? items.length-1 : 0;
  });
  compare(true);
}

function chooseTask() {
  groups = groupBy(tasks.get(task.value), "position");
  const keys = [...groups.keys()].sort((a,b) => a-b);
  position.replaceChildren(...keys.map(k =>
    new Option("Position " + k + " · " + groups.get(k).length, String(k))));
  position.value = String(keys.find(k => groups.get(k).length > 1) ?? keys[0]);
  choosePosition();
}

function advance(now) {
  if (!playing) return;
  draw(elapsed + Math.min(now - lastTime, 120) * Number($("rate").value) / 1000);
  lastTime = now;
  if (playing) handle = requestAnimationFrame(advance);
}

$("play").onclick = () => {
  if (playing) return stop();
  if (elapsed >= ticks.at(-1)) draw(0);
  playing = true;
  $("play").textContent = "Pause";
  lastTime = performance.now();
  handle = requestAnimationFrame(advance);
};
$("prev").onclick = () => { stop(); draw(ticks[Math.max(0,frameAt(ticks,elapsed-1))]); };
$("next").onclick = () => { stop(); draw(ticks[frameAt(ticks,elapsed)+1] ?? ticks.at(-1)); };
cursor.oninput = () => { stop(); draw(Number(cursor.value)); };
task.onchange = chooseTask;
position.onchange = choosePosition;
for (const name of [...tasks.keys()].sort()) {
  const title = name[0].toUpperCase() + name.slice(1).replaceAll("_", " ");
  task.add(new Option(title, name));
}
if (skipped) $("warning").textContent = skipped + " unverified movies excluded.";
chooseTask();
</script>
</body>
</html>"""


def render(archive):
    # Raw script data can contain a premature closing tag even inside JSON.
    data = json.dumps(archive, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return PAGE.replace("__ARCHIVE__", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    print(render(catalog(parser.parse_args().runs)))
