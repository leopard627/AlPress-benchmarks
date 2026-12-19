"""Recompute the published aggregates with Python's standard library only."""
import csv
import re
import statistics
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
GROUPS = ("cargo-test", "git-diff", "git-log", "git-status", "grep")


def require(valid, message):
    if not valid:
        raise ValueError(message)


def read(filename):
    with (RESULTS / filename).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def report(name, rows, expected=None):
    raw, sent = (sum(int(row[k]) for row in rows) for k in ("input", "output"))
    require(raw > 0 and sent > 0, name)
    if expected:
        require((len(rows), raw, sent) == expected, f"{name}: unexpected totals")
    timing = ""
    if "elapsed_ms" in rows[0]:
        timing = f", median {statistics.median(float(r['elapsed_ms']) for r in rows):.2f} ms"
    print(f"{name:22} {len(rows):3d} cases, {raw:6d} → {sent:6d}, {1-sent/raw:.2%}{timing}")


def commands(pipe=False):
    rows = read("pipe.csv" if pipe else "commands.csv")
    cohorts = "A" if pipe else "AB"
    title = "pack" if pipe else "run"
    inputs = {}
    for mode, output in [("default", 11704 if pipe else 23504), ("outline", 8852 if pipe else 17797)]:
        cases = [r for r in rows if r["engine"] == mode]
        keys = {(c, f"{g}.{i}") for c in cohorts for g in GROUPS for i in range(6)}
        require({(r["cohort"], r["case"]) for r in cases} == keys, f"{mode}: invalid case set")
        for row in cases:
            key = (row["cohort"], row["case"])
            require(row["group"] == row["case"].split(".")[0], f"{key}: incorrect group")
            require(inputs.setdefault(key, row["input"]) == row["input"], f"{key}: different input")
            require(row["markers_ok"] == row["exit_ok"] == "1", f"{key}: failed checks")
            expected = 101 if not pipe and row["group"] == "cargo-test" else 0
            require(int(row["expected_exit"]) == expected, f"{key}: unexpected exit condition")
        for name in (*cohorts, *GROUPS):
            report(f"{mode} {name}", [r for r in cases if name in (r["cohort"], r["group"])])
        report(f"{title} {mode}", cases, (len(keys), 35422 if pipe else 70888, output))
    require(len(rows) == 2 * len(keys), "Unexpected row count")


def fixtures():
    rows = read("fixtures.csv")
    require(len({r["sha256"] for r in rows}) == 100, "Fixture hashes")
    for group in sorted({r["group"] for r in rows}):
        report(f"fixed {group}", [r for r in rows if r["group"] == group])
    report("fixed total", rows, (100, 26919, 14526))
    markers = [int(r["markers"]) for r in rows]
    restored = sum(int(r["restored"]) for r in rows)
    require((sum(markers), markers.count(0), restored) == (586, 8, 85), "Fixture checks")
    print(f"{sum(markers)} markers across {len(rows)-markers.count(0)} fixtures, "
          f"{restored} exact replays, {len(rows)-restored} unchanged")


def examples():
    table = (RESULTS / "examples.md").read_text(encoding="utf-8")
    pairs = re.findall(r"^\| [^|]+ \| [a-z]+ \| (\d+) \| (\d+) \|", table, re.M)
    report("synthetic", [{"input": a, "output": b} for a, b in pairs], (30, 18217, 3197))
    require(sum(a == b for a, b in pairs) == 3, "Synthetic passthrough count")


if __name__ == "__main__":
    commands()
    commands(pipe=True)
    fixtures()
    examples()
