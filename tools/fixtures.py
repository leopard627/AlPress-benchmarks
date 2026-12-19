"""Recheck original sizes, literal markers and replay on the pinned fixture set."""
import argparse
import csv
import hashlib
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import tiktoken

SUMMARY = Path(__file__).resolve().parents[1] / "results" / "fixtures.csv"
DIAGNOSTIC = re.compile(
    r"warn|error|fail|panic|exception|traceback|fatal|skipped|ignored|timeout|assert|expected|"
    r"caused by|root cause|denied|오류|실패|경고|원인|\.(?:java|kt|cpp|h|c):\d+|not run|"
    r"(?:unable|could not) to |evidence|^.*(?:\bbuild successful|\bbuild success$)", re.I
)
CLEAN_RUN = re.compile(
    r"^\[INFO\] Tests run: \d+, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: [0-9.]+ s -- in \S+$"
)


def clean(data):
    return re.sub(r"\x1b\[[0-9;]*m", "", data.decode()).replace("\r\n", "\n")


def targets(data, group):
    text = clean(data)
    lines = text.splitlines()
    if group == "pytest":
        errors = {s.strip()[1:].strip() for s in lines
                  if re.match(r"^E\s+\S", s) and not re.fullmatch(r"E\s+\[100%\]", s)}
        errors.update(re.findall(r"[\w./-]+\.py:\d+\b", text))
        errors.update(s.strip() for s in lines if s.startswith('  File "') and '/site-packages/' not in s)
        errors.update(s.strip() for s in lines if re.match(r"^\w*(?:Error|Exception):\s+\S", s))
        return Counter(errors)
    if group == "git-diff":
        return Counter({s.strip() for s in lines if s.startswith(("+", "-"))
                        and not s.startswith(("+++ ", "--- ")) and len(s) > 1})
    return Counter(s.strip() for s in lines
                   if s.strip() and DIAGNOSTIC.search(s) and not CLEAN_RUN.match(s.strip()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True, help="Path to tests/fixtures")
    parser.add_argument("--binary", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    root = args.fixtures.resolve(strict=True)
    encode = tiktoken.get_encoding("o200k_base").encode_ordinary
    with SUMMARY.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 100 or len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("Incomplete or duplicate fixture set")
    markers = replays = raw_total = sent_total = 0
    with tempfile.TemporaryDirectory() as temp:
        def run(*argv, data=b""):
            return subprocess.run(
                [binary, *argv], input=data, cwd=temp, env={"HOME": temp, "PATH": os.defpath},
                capture_output=True, timeout=10, check=True
            ).stdout

        for row in rows:
            path = (root / row["path"]).resolve(strict=True)
            path.relative_to(root)
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError(f"{path.name}: different fixture bytes")
            view = run("pack", row["kind"], data=raw)
            needed = targets(raw, row["group"])
            if sum(needed.values()) != int(row["markers"]):
                raise ValueError(f"{path.name}: different marker count")
            display = clean(view)
            if any(display.count(key) < count for key, count in needed.items()):
                raise ValueError(f"{path.name}: missing marker")
            if view != raw:
                ref = re.match(rb"\[alpress original (\d{20})\]", view)
                if not ref or run("original", ref[1].decode()) != raw:
                    raise ValueError(f"{path.name}: replay mismatch")
                replays += 1
            before, after = len(encode(raw.decode())), len(encode(view.decode()))
            if (before, after, int(view != raw)) != tuple(int(row[k]) for k in ("input", "output", "restored")):
                raise ValueError(f"{path.name}: token count or replay status differs from 0.3.0")
            raw_total += before
            sent_total += after
            markers += sum(needed.values())
    print(f"{len(rows)} fixtures, {raw_total} → {sent_total} tokens, {markers} markers, "
          f"{replays} exact replays, {len(rows)-replays} unchanged")


if __name__ == "__main__":
    main()
