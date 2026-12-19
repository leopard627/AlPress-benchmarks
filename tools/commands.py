"""Measure AlPress on generated projects using Git, grep and offline Cargo."""

import argparse
import csv
import os
import random
import re
import statistics
import string
import subprocess
import tempfile
import time
from pathlib import Path

import tiktoken


SETS = {
    "A": (12192026, (20, 45, 70, 95, 120, 145), (50,) * 6),
    "B": (20261220, (23, 42, 67, 98, 123, 142), (7, 76, 15, 93, 33, 57)),
}
MODES = ("default", "outline")
REPEATS = 5
ENCODER = tiktoken.get_encoding("o200k_base")


def tokens(data):
    return len(ENCODER.encode_ordinary(data.decode("utf-8")))


def validate_search(raw, view, mode):
    shown = set(view.splitlines())
    for line in raw.splitlines():
        _, number, declaration = line.split(b":", 2)
        name = declaration.split()[2]
        if mode == "outline":
            if line not in shown and number + b" " + name not in shown:
                raise ValueError("Missing line number / name pair")
        elif name not in view or number not in view or declaration.split(b'"')[1].split()[-1] not in view:
            raise ValueError("Missing search marker")


def project(binary, cohort, index, size, position, root, rust_bin, pipe):
    seed = SETS[cohort][0]
    rng = random.Random(seed + index)
    repo = root / "review"
    repo.mkdir()
    env = dict(
        HOME=str(root), PATH=os.pathsep.join([str(rust_bin), "/usr/local/bin", os.defpath]),
        XDG_CONFIG_HOME=str(root / "config"), XDG_DATA_HOME=str(root / "data"),
        LANG="en_US.UTF-8", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_DATE="2026-01-01T00:00:01Z", GIT_COMMITTER_DATE="2026-01-01T00:00:01Z",
        CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUST_TEST_THREADS="1",
        DO_NOT_TRACK="1", NO_COLOR="1",
    )

    def run(*argv, expected=0, data=b""):
        r = subprocess.run(argv, cwd=repo, env=env, input=data, capture_output=True, timeout=45)
        if r.returncode != expected:
            raise RuntimeError(f"{argv[0]} returned {r.returncode}, expected {expected}")
        return r

    def word():
        return "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randrange(6, 12)))

    def check(kind, command, markers, exit_code=0):
        plain = run(*command, expected=exit_code)
        source = plain.stdout + plain.stderr
        required = [s.encode() for s in markers]
        if not all(t in source for t in required):
            raise ValueError(f"{kind}: baseline missing a marker")
        sizes = {mode: [] for mode in MODES}
        durations = {mode: [] for mode in MODES}
        expected = 0 if pipe else exit_code
        for trial in range(REPEATS):
            order = list(MODES)
            rng.shuffle(order)
            for mode in order:
                flag = ["--outline"] if mode == "outline" else []
                if pipe:
                    fmt = {"cargo-test": "tests", "grep": "search"}.get(kind, "git")
                    argv = [binary, "pack", fmt, *flag]
                else:
                    argv = [binary, "run", *flag, "--", *command]
                start = time.perf_counter_ns()
                result = run(*argv, expected=expected, data=source if pipe else b"")
                durations[mode].append((time.perf_counter_ns() - start) / 1e6)
                view = result.stdout + result.stderr
                sizes[mode].append(tokens(view))
                if not all(t in view for t in required):
                    raise ValueError(f"{kind}: missing marker for {mode}")
                if kind == "grep":
                    validate_search(source, view, mode)
                if trial == 0:
                    ref = re.match(rb"\[alpress original (\d{20})\]", result.stdout)
                    if ref:
                        restored = run(binary, "original", ref[1].decode()).stdout
                        if kind == "cargo-test" and not pipe:
                            # Separate invocations have distinct timings and thread IDs.
                            if not all(t in restored for t in required + [b"test result: FAILED"]):
                                raise ValueError("Failure missing from Cargo replay")
                        elif restored != (source if pipe else plain.stdout):
                            raise ValueError(f"{kind}: replay mismatch")
        return [
            dict(cohort=cohort, case=f"{kind}.{index}", group=kind, engine=mode,
                 input=tokens(source), output=statistics.median(sizes[mode]),
                 markers_ok=1, exit_ok=1, expected_exit=expected,
                 elapsed_ms=round(statistics.median(durations[mode]), 3))
            for mode in MODES
        ]

    run("git", "init", "-q", "-b", "demo")
    run("git", "config", "user.name", "Fixture")
    run("git", "config", "user.email", "fixture@example.invalid")
    run("git", "config", "core.hooksPath", os.devnull)
    folder = repo / "packages/checkout/services"
    folder.mkdir(parents=True)
    names = [word() + ".ts" for _ in range(size)]
    for name in names:
        (folder / name).write_text(f'export const {word()} = "draft";\n')
    search = repo / "packages/checkout/report.ts"
    lines = [f'export const {word()} = "entry {word()}";\n' for _ in range(size)]
    key = "invoice_" + word()
    at = size * position // 100
    lines[at] = f'export const {key} = "entry initial";\n'
    search.write_text("".join(lines))
    run("git", "add", "packages")
    run("git", "commit", "-qm", "initial commit")
    ticket = "fix_" + word()
    for j in range(14 + index * 3):
        title = ticket if j == 3 else f"Review {word()} {word()}"
        run("git", "commit", "--allow-empty", "-qm", title)
    lines[at] = f'export const {key} = "entry revised";\n'
    search.write_text("".join(lines))
    yield from check("git-log", ["git", "log"], [ticket])
    yield from check("git-diff", ["git", "diff"], [key, "entry initial", "entry revised"])
    yield from check("grep", ["grep", "-n", "-H", "entry", str(search.relative_to(repo))],
                     [key, str(at + 1)])
    for name in names:
        (folder / name).write_text(f'export const {word()} = "done";\n')
    yield from check("git-status", ["git", "status"], [names[size // 2], "demo"])

    (repo / "src").mkdir()
    (repo / "Cargo.toml").write_text('[package]\nname="checkout"\nversion="0.1.0"\nedition="2024"\n')
    cause = "unavailable_" + word()
    tests = "".join(f"#[test] fn test_{word()}(){{}}\n" for _ in range(size))
    tests += f'#[test] fn test_{key}(){{ panic!("{cause}"); }}\n'
    (repo / "src/lib.rs").write_text(tests)
    run("cargo", "test", expected=101)  # Warm build. One intentional failure.
    yield from check("cargo-test", ["cargo", "test"], [key, cause], exit_code=101)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--pipe", action="store_true", help="Replay just cohort A through pack")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    rust_bin = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()) / "bin"
    rows = []
    for cohort, (_, sizes, positions) in SETS.items():
        if args.pipe and cohort != "A":
            continue
        for i, (size, pct) in enumerate(zip(sizes, positions, strict=True)):
            with tempfile.TemporaryDirectory() as workspace:
                rows.extend(project(binary, cohort, i, size, pct, Path(workspace), rust_bin, args.pipe))
            print(f"{cohort} {i+1}/{len(sizes)} checked", flush=True)
    with args.output.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
