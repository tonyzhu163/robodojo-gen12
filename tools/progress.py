"""Render the audited development panels as a standalone HTML document.

    python -B tools/progress.py RUNS/trials.jsonl > RUNS/progress.html

The input is private. Only public task labels, source fingerprints, sizes,
phases and aggregate or paired slot outcomes may appear in the output.
"""
import argparse
import json
import math
from pathlib import Path
import re

import frontier
from trials import TASKS


PHASES = {"expand": "Expansion", "algorithmic": "Algorithmic compression",
          "formatting": "Formatting compression", "repeat": "Repeat"}
TASK_LABELS = [name[0].upper() + name.replace("_", " ")[1:]
               for name in TASKS.values()]


def panels(records):
    """Join the audited curve back to its observations without exporting private names."""
    records = list(records)
    index = {row["trial"]: row["bits"] for row in records}
    if len(index) != len(records):
        raise ValueError("ambiguous trial identity")
    result = []
    for number, point in enumerate(frontier.curve(records), 1):
        bits = [index[point["trial"]][task] for task in TASKS.values()]
        if not all(re.fullmatch("[01-]{20}", s) for s in bits):
            raise ValueError("expected twenty scheduled outcomes per task")
        flat = "".join(bits)
        if not (type(point["policy_bytes"]) is int and point["policy_bytes"] > 0
                and re.fullmatch("[0-9a-f]{40}", point["commit_sha"])
                and re.fullmatch("[0-9a-f]{64}", point["policy_sha256"])
                and point["successes"] == flat.count("1")
                and point["missing"] == flat.count("-")
                and point["reported"] == len(flat) - flat.count("-")
                and point["macro"] == flat.count("1") / len(flat)):
            raise ValueError("source identifiers or scheduled outcomes disagree")
        result.append(dict(label=f"P{number:02d}", bits=bits,
                           phase=point["phase"], commit=point["commit_sha"],
                           digest=point["policy_sha256"], size=point["policy_bytes"],
                           delta=point["delta_bytes"], wins=flat.count("1"),
                           missing=flat.count("-"), scheduled=len(flat),
                           complete=point["complete"], pareto=point["pareto"]))
    return result


def paired(a, b):
    """Encode matched slots as gain, loss, retained win, shared miss or unpaired."""
    codes = {"01": "+", "10": "-", "11": "w", "00": "."}
    return ["".join(codes.get(u+v, "?") for u, v in zip(left, right))
            for left, right in zip(a["bits"], b["bits"])]


def percent(p):
    return f'{100*p["wins"]/p["scheduled"]:.2f}'.rstrip("0").rstrip(".") + "%"


def signed(n):
    return f"{n:+,}".replace("-", "−") if n else "0"


def byte_axis(points):
    """Choose integer ticks, even if all policies have the same size."""
    sizes = [p["size"] for p in points]
    lo, hi = min(sizes), max(sizes)
    span = hi - lo or max(10, hi / 5)
    factor = 10 ** max(0, math.floor(math.log10(span / 4)))
    step = next(n*factor for n in (1, 2, 5, 10) if 4*n*factor >= span)
    start = max(0, math.floor((lo-.12*span)/step)*step)
    stop = math.ceil((hi+.12*span)/step)*step
    return list(range(start, stop+1, step))


def chart(points):
    xs = byte_axis(points)
    ymax = min(100, max(25, math.ceil(max(100*p["wins"]/p["scheduled"]
                                          for p in points)/10+0.5)*10))
    tick = 5 if ymax <= 30 else 10 if ymax <= 60 else 20
    ymax = math.ceil(ymax/tick)*tick
    left, right, top, base = 66, 746, 42, 300
    svg = ['<svg viewBox="0 0 800 374" role="img" aria-labelledby="chartTitle chartDesc">',
           '<title id="chartTitle">Success against policy size</title>',
           '<desc id="chartDesc">Higher and farther left is better. Only complete panels '
           'can be on the frontier. All points are listed in the source table.</desc>']

    def x(value):
        return left + (right-left)*(value-xs[0])/(xs[-1]-xs[0])

    def y(value):
        return base - (base-top)*value/ymax

    def xy(p):
        return x(p["size"]), y(100*p["wins"]/p["scheduled"])

    def text(u, v, label, anchor="middle", cls="tick"):
        svg.append(f'<text x="{u:.2f}" y="{v:.2f}" class="{cls}" text-anchor="{anchor}">{label}</text>')

    text(left, 18, "SUCCESS", "start", "axis")
    for value in range(0, ymax+1, tick):
        h = y(value)
        svg.append(f'<path class="grid" d="M{left} {h:.2f}H{right}"/>')
        text(left-12, h+5, f"{value:g}%", "end")
    for size in xs:
        u = x(size)
        svg.append(f'<path class="vert" d="M{u:.2f} {top}V{base}"/>')
        text(u, base+25, f"{size:,}")
    text((left+right)/2, 362, "POLICY SIZE  /  UTF-8 BYTES", cls="axis")

    # A step indicates the best observed success under a given byte budget.
    best = sorted(set(xy(p) for p in points if p["pareto"]))
    for u,v in best:
        svg.append(f'<path class="guide" d="M{left} {v:.2f}H{u:.2f}V{base}"/>')
    if len(best) >= 2:
        path = f"M{best[0][0]:.2f} {best[0][1]:.2f}"
        for u, v in best[1:]:
            path += f"H{u:.2f}V{v:.2f}"
        svg.append(f'<path class="frontier" d="{path}"/>')

    leaders, start = [], len(svg)
    groups = {}
    for p in points:
        groups.setdefault(xy(p), []).append(p)
    occupied = [(u-12, v-12, u+12, v+12) for u, v in groups]
    for (u, v), group in sorted(groups.items(), key=lambda g: not any(p["pareto"] for p in g[1])):
        representative = max(group, key=lambda p: (p["pareto"], p["complete"]))
        label = representative["label"] if len(group) == 1 else f"{len(group)} panels"
        if len(group) == 2:
            label = group[0]["label"] + "/" + group[1]["label"][1:]
        note = " · ".join(p["label"] for p in group)
        svg.append(f'<g transform="translate({u:.2f} {v:.2f})"><title>{note} · '
                   f'{percent(representative)} · {representative["size"]:,} bytes</title>')
        if representative["pareto"]:
            svg.append('<circle r="12" class="halo"/>')
        if representative["complete"]:
            svg.append(f'<circle r="7" class="point {representative["phase"]}"/>')
        if any(not p["complete"] for p in group):
            r = 17 if representative["complete"] else 9
            svg.append(f'<circle r="{r}" class="inactive"/>')
            if not representative["complete"]:
                svg.append('<path class="cross" d="M-3 -3L3 3M3 -3L-3 3"/>')
        svg.append('</g>')
        status = "Frontier" if representative["pareto"] else "Complete" if representative["complete"] else "Incomplete"
        # Avoid other points and annotations. The table keeps every value
        # available even for dense groups or exact coordinate ties.
        for dx, dy in ((18, -46), (-170, -46), (18, 8), (-170, 8), (-76, -66), (-76, 18)):
            a, b = u+dx, v+dy
            if a < left or a+152 > 797 or b < 5 or b+44 > base:
                continue
            if any(a < r and a+152 > l and b < bottom and b+44 > t for l,t,r,bottom in occupied):
                continue
            occupied.append((a,b,a+152,b+44))
            end_x = min(a+137, max(a+10, u))
            end_y = min(b+34, max(b+11, v))
            leaders.append(f'<path class="leader" d="M{u:.2f} {v:.2f}L{end_x:.2f} {end_y:.2f}"/>')
            text(a+4, b+17, f"{label} · {percent(representative)}", "start", "annotation")
            text(a+4, b+36, f'{representative["size"]:,} B · {status}', "start", "caption")
            break
    # Leader lines sit behind the points and preserve their coordinates.
    return "".join(svg[:start]+leaders+svg[start:]) + "</svg>"


def accounting(points):
    rows = []
    for p in points:
        state = "Frontier" if p["pareto"] else "Complete" if p["complete"] else "Incomplete"
        delta = "—" if p["delta"] == "" else signed(p["delta"])
        rows.append(f"""<tr>
          <th scope="row">{p['label']}</th>
          <td><i class="dot {p['phase']}"></i>{PHASES[p['phase']]}</td>
          <td>{p['size']:,}</td><td>{delta}</td>
          <td>{p['wins']} / {p['scheduled']} <small>{percent(p)}</small></td>
          <td>{p['missing']}</td><td>{state}</td>
          <td><details><summary>{p['commit'][:9]}</summary>
            <strong>Commit SHA</strong><code>{p['commit']}</code>
            <strong>Policy SHA-256</strong><code>{p['digest']}</code>
          </details></td></tr>""")
    return "".join(rows)


def chosen(points):
    """Compare the first formatting run to the preceding final expansion."""
    compact = next((i for i, p in enumerate(points) if p["phase"] == "formatting"), None)
    if compact is not None:
        reference = next((i for i in reversed(range(compact)) if points[i]["phase"] == "expand"), None)
        if reference is not None:
            return reference, compact


def shortcuts(points):
    pair = chosen(points)
    if pair is None:
        return ""
    a, b = pair
    links = [(a, b, "Full compression")]
    for i in range(a+1, len(points)):
        x, y = points[i-1:i+1]
        phase = y["phase"]
        if phase == "repeat" and x["digest"] == y["digest"]:
            links.append((i-1, i, "Repeat compact" if i > b else "Repeat expanded"))
        elif phase == "algorithmic":
            links.append((a, i, "Shared algorithms"))
        elif i == b:
            links.append((i-1, b, "Source compaction"))
    return '<div class="direct">' + "".join(
        f'<button data-a="{u}" data-b="{v}">{name}</button>' for u, v, name in links) + "</div>"


def comparison(points):
    defaults = [i for i, point in enumerate(points) if point["complete"]]
    a, b = defaults[-2:] if len(defaults) >= 2 else (0, len(points)-1)
    if len(defaults) == 1 and defaults[0] not in (a, b):
        a = defaults[0]
    a, b = chosen(points) or (a, b)

    def picker(title, index, ident):
        options = []
        for i, p in enumerate(points):
            state = "" if p["complete"] else " · incomplete"
            chosen = " selected" if index == i else ""
            options.append(f'<option value="{i}"{chosen}>{p["label"]} · {p["size"]:,} bytes{state}</option>')
        return f'<label>{title}<select id="{ident}">{"".join(options)}</select></label>'

    # Export only numeric measurements and the paired outcomes. No raw
    # ledger records, job identifiers or free text go into the document.
    public = [{"size": p["size"], "wins": p["wins"],
               "scores": [s.count("1") for s in p["bits"]],
               "pair": [paired(p, other) for other in points]} for p in points]
    rows = "".join(f'<tr><th scope="row">{task}</th><td></td><td></td><td></td>'
                   '<td></td><td></td><td class="slots"></td></tr>' for task in TASK_LABELS)
    return f"""
    {shortcuts(points)}
    <div class="pickers">
      {picker("A · Reference", a, "first")}{picker("B · Comparison", b, "second")}
      <button id="swap" aria-label="Swap reference and comparison">⇄ Swap</button>
    </div>
    <div id="summary" aria-live="polite"></div>
    <div class="legend">
      <span><i class="gain">+</i>Gained</span><span><i class="loss">−</i>Lost</span>
      <span><i class="kept">●</i>Kept win</span><span><i class="miss">·</i>Both missed</span>
      <span><i class="skip">?</i>Unpaired</span>
    </div>
    <div class="scroll" tabindex="0" role="region" aria-label="Per-task comparison">
    <table id="comparison"><thead><tr><th scope="col">Task</th><th scope="col">A wins</th>
    <th scope="col">B wins</th><th scope="col">Gained</th><th scope="col">Lost</th>
    <th scope="col">Matched</th><th scope="col">Scheduled slots · 01–20</th></tr></thead>
    <tbody>{rows}</tbody></table></div>
    <script type="application/json" id="measurements">{json.dumps(public,separators=(',',':'))}</script>
    """


STYLE = """
:root{color-scheme:light;--ink:#142c32;--muted:#4f6569;--sea:#007763;--red:#a03c2a;
 --paper:#faf9f4;--edge:#d9ded9;--green:#b8efd6;--mono:ui-monospace,Consolas,monospace}
*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif;margin:0;font-variant-numeric:tabular-nums}
main{max-width:1240px;margin:auto;padding:28px clamp(16px,4vw,55px) 52px}
header,.key,.legend,.pickers,.top{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.top{justify-content:space-between}
header{border-bottom:1px solid var(--ink);padding-bottom:13px}
.brand,.kicker,.axis,label{font:600 12px/1.5 var(--mono);text-transform:uppercase;letter-spacing:.09em}
.brand{display:inline-flex;align-items:center;gap:10px}
.brand:before{content:"";width:16px;height:16px;border:5px solid var(--sea);border-radius:50%}
.kicker{color:var(--sea)}
h1,h2,.headline{font-family:Georgia,serif;font-weight:400;line-height:1.1;letter-spacing:-.035em;margin:0}
h1{font-size:clamp(38px,5vw,68px);margin:26px 0 7px}
h2{font-size:clamp(26px,3vw,36px);margin-bottom:8px}
p{margin:0;color:var(--muted)}
.hero{display:grid;grid-template-columns:minmax(0,1fr) 276px;margin:24px 0 15px;border:1px solid var(--edge);background:white}
.plot{padding:18px 18px 10px;min-width:0}
svg{display:block;width:100%;height:auto}
svg text{font:14px var(--mono);fill:var(--muted)}
.grid,.vert{fill:none;stroke:#d7dfdd;stroke-width:1}
.vert{stroke-dasharray:3 5}
.guide{stroke:#65ab9d;stroke-width:1.5;stroke-dasharray:3 4;fill:none}
.frontier,.halo{stroke:var(--sea);stroke-width:2.5;fill:none}
.inactive,.cross{stroke:#627279;stroke-width:2;fill:none}
.inactive{stroke-dasharray:4 3}
.leader{fill:none;stroke:#91a7a4;stroke-width:1.2}
.point{stroke:white;stroke-width:1.6}
.annotation,.caption{paint-order:stroke;stroke:white;stroke-width:6px;stroke-linejoin:round}
.annotation{font:bold 16px var(--mono);fill:var(--ink)}
.caption{font:13px system-ui,sans-serif}
aside{background:#102f34;color:#fff;padding:24px;display:flex;flex-direction:column;justify-content:center;gap:15px}
aside .kicker{color:var(--green)}
.headline{font-size:clamp(44px,5vw,64px);margin-bottom:5px}
aside p{font-size:14px;color:#c9dcdd}
aside strong{font:500 20px var(--mono)}
.note{border-top:1px solid #446269;padding-top:14px}
.key,.legend{font-size:13px;color:var(--muted)}
.key span,.legend span{display:inline-flex;align-items:center;gap:6px}
.key{margin:0 8px}
i{display:inline-grid;place-items:center;font:600 12px var(--mono);width:16px;height:19px;border-radius:3px}
.dot{height:10px;width:10px;border-radius:50%;margin-right:5px}
.expand{background:#007763;fill:#007763}
.algorithmic{background:#5250a0;fill:#5250a0}
.formatting{background:#ba5c16;fill:#ba5c16}
.repeat{background:#466d90;fill:#466d90}
.ring,.hollow{border-radius:50%;height:15px;width:15px;border:2px solid var(--sea)}
.hollow{border:2px dashed var(--muted)}
section{margin-top:36px;border-top:1px solid var(--ink);padding-top:24px}
.pickers{margin:16px 0;align-items:flex-end}
.direct{display:flex;gap:7px;flex-wrap:wrap;margin:16px 0 0}
.direct button{background:#edf1ec;color:var(--ink);border-color:transparent;font-size:14px;padding:7px 12px}
.direct button:hover,.direct button[aria-pressed=true]{background:var(--sea);color:white}
label{display:grid;gap:4px;color:var(--muted);flex:1;min-width:min(255px,100%)}
select,button{font:500 15px system-ui;padding:10px 12px;border:1px solid #93a8a7;color:var(--ink);background:white;cursor:pointer;border-radius:5px}
select{width:100%;min-width:0}
button{background:var(--ink);color:white}
:focus-visible{outline:3px solid #a75f13;outline-offset:2px}
#summary{display:flex;gap:14px;flex-wrap:wrap;background:#edf1ec;padding:16px;margin-bottom:18px}
#summary span{display:grid;font:500 22px var(--mono);flex:1}
#summary small{white-space:nowrap;font:13px system-ui;color:var(--muted);margin:4px 0 0}
.scroll{overflow:auto;margin-top:14px}
table{border-collapse:collapse;width:100%;text-align:right;font-size:14px}
th,td{padding:10px 9px;border-bottom:1px solid var(--edge);white-space:nowrap}
th:first-child,td:first-child,td:nth-child(2),th:nth-child(2){text-align:left}
#comparison td:nth-child(2),#comparison th:nth-child(2){text-align:right}
td:first-child,th:first-child{padding-left:0}
th{font-weight:500}
thead th{color:var(--muted);font-size:13px}
tbody tr:hover{background:#eef2ec}
td{font-family:var(--mono)}
.gain{background:#b4e9d9;color:#00473a}
.loss{background:#ffd4c4;color:#842c1b}
.kept{background:#174950;color:white}
.miss{background:#e2e7e3;color:#556766}
.skip{background:transparent;color:#53686f;outline:1px dashed #839597;outline-offset:-1px}
.slots i{margin-left:3px}
.slots i:nth-child(5n+1){margin-left:8px}
#comparison td:nth-child(4){color:var(--sea)}
#comparison td:nth-child(5){color:var(--red)}
details{max-width:218px;text-align:left}
details[open]{white-space:normal}
details strong{font:600 12px system-ui}
summary{cursor:pointer;color:var(--sea)}
code{display:block;overflow-wrap:anywhere}
small{color:var(--muted)}
footer{font-size:13px;margin-top:30px;padding-top:16px;border-top:1px solid var(--edge)}
@media(max-width:900px){.hero{grid-template-columns:1fr}aside{display:grid;grid-template-columns:1fr 1fr}.plot{padding:12px 4px}.headline{font-size:42px}}
@media(max-width:580px){.plot{overflow:auto}.plot svg{width:590px}.key{gap:8px}aside{display:flex}#summary span{min-width:115px}.legend{gap:8px}}
@media print{main{padding:0}.scroll{overflow:visible}table{font-size:10px}th,td{padding:4px}.slots i{width:8px;height:12px;font-size:9px}.hero,table{break-inside:avoid}*{print-color-adjust:exact}}
"""


SCRIPT = """
"use strict";
const data = JSON.parse(document.getElementById("measurements").textContent);
const first = document.getElementById("first");
const second = document.getElementById("second");
const key = {
  "+": ["gain", "+", "Gained"], "-": ["loss", "−", "Lost"],
  "w": ["kept", "●", "Kept win"], ".": ["miss", "·", "Both missed"],
  "?": ["skip", "?", "Missing in at least one panel"]
};
const signed = n => (n > 0 ? "+" : "") + n.toLocaleString("en-US");
function change() {
  const a = data[first.value], b = data[second.value];
  document.querySelectorAll(".direct button").forEach(button => {
    button.setAttribute("aria-pressed", String(button.dataset.a === first.value && button.dataset.b === second.value));
  });
  const slots = a.pair[second.value];
  const count = (s, k) => s.split(k).length - 1;
  const all = slots.join("");
  const fields = [
    [signed(b.size - a.size), "Bytes · B − A"],
    [signed(b.wins - a.wins), "Total wins · B − A"],
    [count(all, "+"), "Wins gained"],
    [count(all, "-"), "Wins lost"],
    [all.length - count(all, "?"), "Matched slots"],
    [count(all, "?"), "Unpaired slots"]
  ];
  const summary = document.getElementById("summary");
  summary.replaceChildren();
  for (const [value, caption] of fields) {
    const card = document.createElement("span");
    const label = document.createElement("small");
    label.textContent = caption;
    card.append(String(value), label);
    summary.append(card);
  }
  const rows = document.getElementById("comparison").tBodies[0].rows;
  slots.forEach((s, i) => {
    const cells = rows[i].cells;
    const n = s.length - count(s, "?");
    cells[1].textContent = a.scores[i] + " / 20";
    cells[2].textContent = b.scores[i] + " / 20";
    cells[3].textContent = n ? count(s, "+") : "—";
    cells[4].textContent = n ? count(s, "-") : "—";
    cells[5].textContent = n + " / 20";
    cells[6].replaceChildren();
    Array.from(s).forEach((c, j) => {
      const box = document.createElement("i");
      const [css, symbol, meaning] = key[c];
      box.className = css;
      box.textContent = symbol;
      box.title = "Slot " + (j+1) + " · " + meaning;
      box.setAttribute("role", "img");
      box.setAttribute("aria-label", box.title);
      cells[6].append(box);
    });
  });
}
document.querySelectorAll(".direct button").forEach(button => {
  button.onclick = () => {
    first.value = button.dataset.a;
    second.value = button.dataset.b;
    change();
  };
});
first.onchange = second.onchange = change;
document.getElementById("swap").onclick = () => {
  [first.value, second.value] = [second.value, first.value];
  change();
};
change();
"""


def render(records):
    points = panels(records)
    head = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Gen12 · Success and source size</title>
<style>{STYLE}</style></head>
<body><main>
<header><div class="brand">RoboDojo / Gen12</div><div class="kicker">Clean development · Seed 0</div></header>
<h1>Success and source size</h1>
<p>Each panel schedules 20 attempts on each of 12 tasks. Higher success and fewer bytes move a policy toward the upper left.</p>"""
    tail = """<footer><p>This report covers clean Seed 0 development only. Sealed evaluation has no score here.</p></footer>
</main></body></html>"""
    if not points:
        return head + "<p>No full panels recorded.</p>" + tail
    complete = [p for p in points if p["complete"]]
    best = max(complete, key=lambda p: (p["wins"], -p["size"]), default=None)
    selection = chosen(points)
    if selection:
        a, b = selection
        p = points[b]
        state = " · incomplete" if not p["complete"] else ""
        lead = f"""<div><div class="kicker">Primary · {p['label']}{state}</div>
        <div class="headline">{percent(p)}</div>
        <p>{p['wins']} wins / {p['scheduled']} scheduled</p></div>
        <div><strong>{p['size']:,} bytes</strong>
        <p>{points[a]['size'] - p['size']:,} fewer than {points[a]['label']}</p></div>"""
        for other in points[b+1:]:
            if other['phase'] == 'repeat' and other['digest'] == p['digest']:
                codes = "".join(paired(p, other))
                changed = codes.count("+") + codes.count("-")
                matched = len(codes) - codes.count("?")
                lead += f"""<div><strong>{other['label']} · {other['wins']} / {other['scheduled']}</strong>
                <p>Same program. {changed} of {matched} matched outcomes changed.</p></div>"""
                break
        if not complete:
            lead += '<p>No frontier yet</p>'
    elif best:
        lead = f"""<div><div class="kicker">Best complete · {best['label']}</div>
        <div class="headline">{percent(best)}</div>
        <p>{best['wins']} wins / {best['scheduled']} scheduled</p></div>
        <div><strong>{best['size']:,} bytes</strong><p>{PHASES[best['phase']]}</p></div>"""
    else:
        lead = '<div><div class="kicker">Incomplete data</div><div class="headline">No frontier yet</div></div>'
    legend = "".join(f'<span><i class="dot {phase}"></i>{label}</span>'
                     for phase, label in PHASES.items())
    return head + f"""
    <div class="hero">
      <div class="plot" tabindex="0" role="region" aria-label="Success and source size chart">
        {chart(points)}
        <div class="key"><span><i class="ring"></i>Pareto frontier</span>
          <span><i class="hollow">×</i>Incomplete · excluded</span></div>
      </div>
      <aside>
        {lead}
        <div class="note"><strong>{len(complete)} / {len(points)}</strong>
        <p>Complete panels</p></div>
        <p>The frontier shows the most wins achievable at each byte budget among complete runs. Repeats reuse the same layouts.</p>
      </aside>
    </div>
    <div class="legend">{legend}</div>
    <section>
      <h2>What changed by task?</h2>
      <p>Wins use all 20 scheduled slots. Gains and losses compare B with A only where both outcomes were reported.</p>
      <noscript>Enable JavaScript for paired comparisons. The chart and source table remain available.</noscript>
      {comparison(points).strip()}
    </section>
    <section>
      <h2>Source accounting</h2>
      <p>Panels follow ledger order. Size is the raw UTF-8 byte count of the policy source. The byte change is relative to the preceding full panel. Open a revision for its full hashes.</p>
      <div class="scroll" tabindex="0" role="region" aria-label="Panel results and source revisions">
      <table><thead><tr><th>Panel</th><th>Source phase</th><th>Bytes</th><th>Δ bytes</th>
        <th>Wins / scheduled</th><th>Missing</th><th>Status</th><th>Revision</th></tr></thead>
        <tbody>{accounting(points)}</tbody>
      </table></div>
      <p><small>Missing slots count as failures in the scheduled score. Eligibility requires every slot to be reported and every run to finish. Partial task sweeps are omitted.</small></p>
    </section>
    <script>{SCRIPT}</script>
    """ + tail


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    with parser.parse_args().ledger.open(encoding="utf-8") as source:
        print(render(map(json.loads, source)))
