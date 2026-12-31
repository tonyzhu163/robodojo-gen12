"""CPU-only report checks. Synthetic panels never enter the real report."""
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frontier
import progress


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = set()
        self.options = []
        self.payload = None
        self.reading = False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        assert tag not in ("link", "img", "iframe", "a", "form", "object", "video")
        assert not {"src", "href", "action", "onload"} & fields.keys()
        if "id" in fields:
            assert fields["id"] not in self.ids
            self.ids.add(fields["id"])
        if tag == "option":
            self.options.append(fields["value"])
        if fields.get("id") == "measurements":
            self.reading = True

    def handle_data(self, text):
        if self.reading:
            self.payload = json.loads(text)
            self.reading = False


def verify(records):
    points = progress.panels(records)
    official = list(frontier.curve(records))
    html = progress.render(records)
    assert all(line.rstrip() == line for line in html.splitlines())
    page = Page(html)
    assert len(points) == len(official)
    assert page.options == list(map(str, range(len(official)))) * 2
    assert all(marker not in html for marker in (
        "fetch(", "http:", "https:", "file:", "/Users/", "job-", "private_marker"))
    if not official:
        assert "No full panels" in html and page.payload is None
        return points
    svg = ET.fromstring(progress.chart(points))
    assert svg.get("role") == "img"
    assert len(page.payload) == len(points)
    assert len(svg.findall(".//path[@class='frontier']")) == int(
        len({(p["policy_bytes"], p["successes"]) for p in official if p["pareto"]}) > 1)
    assert ("No frontier yet" in html) == (not any(p["complete"] for p in official))
    for i, (p, raw) in enumerate(zip(points, official)):
        assert p["pareto"] == raw["pareto"] and p["complete"] == raw["complete"]
        assert p["size"] == raw["policy_bytes"] and p["wins"] == raw["successes"]
        assert p["delta"] == raw["delta_bytes"] and p["phase"] == raw["phase"]
        assert raw["policy_sha256"] in html and raw["commit_sha"] in html
        assert page.payload[i]["scores"] == [s.count("1") for s in p["bits"]]
        for j, other in enumerate(points):
            enc = page.payload[i]["pair"][j]
            assert len(enc) == 12 and all(len(row) == 20 for row in enc)
            for u, v, found in zip("".join(p["bits"]), "".join(other["bits"]), "".join(enc)):
                if "-" in (u, v):
                    assert found == "?"
                elif u != v:
                    assert found == ("+" if v == "1" else "-")
                else:
                    assert found == ("w" if u == "1" else ".")
    return points


def specimen(i, size, wins, missing=0, phase="expand", done=True):
    bits = "1"*wins + "0"*(240-missing-wins) + "-"*missing
    hidden = f"private_marker_{i}</script>"
    return dict(trial=hidden, notes=hidden, phase=phase, commit_sha=f"{i:040x}",
                policy_sha256=f"{i:064x}", policy_bytes=size, mode="official-fast",
                seed=0, trace=False, num_envs=10, num_envs_mode="official", eval_num=20,
                scheduled=240, successes=wins, reported=240-missing, missing=missing,
                returned=240-missing, macro=wins/240, shared_runtime=hidden[:14],
                layout_sha256={}, jobs={hidden: {"status": "completed" if done else "failed"}},
                bits={task: bits[20*k:20*(k+1)] for k, task in enumerate(progress.TASKS.values())})


def main(ledger):
    complete = specimen(1, 100000, 130)
    incomplete = specimen(2, 100000, 207, 20)
    verify([])
    verify([complete])
    verify([incomplete])
    pair = verify([incomplete, complete])
    assert [p["pareto"] for p in pair] == [False, True]
    assert progress.paired(*pair)[-1] == "?"*20
    same = verify([complete, specimen(3, 100000, 130, phase="repeat")])
    assert all(p["pareto"] for p in same)
    assert len(progress.byte_axis(same)) >= 2
    verify([complete, specimen(4, 100001, 131), specimen(5, 99999, 128, phase="algorithmic"),
            specimen(6, 99998, 128, phase="formatting"), specimen(7, 99000, 200, done=False)])
    primary = specimen(9, 60000, 170, phase="formatting")
    repeat = specimen(10, 60000, 181, phase="repeat") | {"policy_sha256": primary["policy_sha256"]}
    sequence = [complete, specimen(8, 95000, 178, phase="algorithmic"), primary, repeat]
    points = verify(sequence)
    assert progress.chosen(points) == (0, 2)
    page = progress.render(sequence)
    assert "Primary · P03" in page and "P04 · 181 / 240" in page
    assert "11 of 240 matched outcomes changed" in page
    assert 'data-a="2" data-b="3"' in page
    assert page.count('value="0" selected') == page.count('value="2" selected') == 1
    sparse = [complete, specimen(11, 55000, 130, 16, phase="formatting"), repeat]
    assert "Primary · P02 · incomplete" in progress.render(sparse)
    assert "Repeat compact" not in progress.render(sparse)
    assert progress.chosen(verify([complete])) is None
    for override in ({"seed": 1}, {"trace": True}, {"policy_sha256": "</script>"},
                     {"successes": 100}, {"reported": 230}):
        try:
            progress.render([complete | override])
        except ValueError:
            continue
        raise AssertionError(f"invalid metadata accepted: {override}")
    with ledger.open(encoding="utf-8") as f:
        records = list(map(json.loads, f))
    points = verify(records)
    # Private text, timing, paths, allocation metadata and runtime details
    # have no effect on the generated archive.
    masked = [r | dict(trial=f"private_marker{i}", notes="private_marker",
                       jobs={str(j): {"status": job["status"]}
                             for j, job in enumerate(r["jobs"].values())})
              for i, r in enumerate(records)]
    assert progress.render(records) == progress.render(masked)
    print(len(records), "ledger rows", len(points), "panels", sum(p["pareto"] for p in points), "frontier")
    if len(points) >= 2:
        encoded = "".join(progress.paired(*points[-2:]))
        print("last two panels", encoded.count("+"), "gains", encoded.count("-"), "losses",
              encoded.count("?"), "unpaired")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
