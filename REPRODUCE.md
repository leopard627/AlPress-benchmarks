# Reproduce the results · 재현 방법

[English results](README.md) · [한국어 결과](README.ko.md)

## 1. Audit the tables · 표 검산

Download the tagged repository or clone it. From its root, run the following with Python 3.10+. The first check uses only the CSV and Markdown files. It validates totals, paired cases, exit checks and counts without running AlPress.

태그가 붙은 저장소를 내려받고 최상위 폴더에서 실행하세요. Python 3.10 이상이면 됩니다. 표 검산은 CSV와 Markdown만 사용합니다. 실제 필터 동작과 복원을 다시 시험하려면 2단계부터 진행하세요.

```sh
python3 tools/verify.py
```

| Data · 자료 | Contents · 내용 |
|---|---|
| [commands.csv](results/commands.csv) | 120 rows for 60 cases × 2 modes · 같은 60건에 각 모드를 적용한 120행 |
| [pipe.csv](results/pipe.csv) | 60 rows for the same 30 cases in set A × 2 modes · A 묶음을 두 모드로 재검증한 60행 |
| [fixtures.csv](results/fixtures.csv) | File paths, SHA-256, filters, tokens, marker and replay counts · 파일별 경로, 해시, 필터, 토큰, 문구와 복원 수 |
| [examples.md](results/examples.md) | 30 synthetic cases and aggregate checks · 합성 예제별 토큰과 검사 결과 |

**Reduction** = `100 × (1 − sum(first output tokens) / sum(original tokens))`. We round after aggregation. Per-command input includes stdout and stderr. The reference ID used to recover an original is counted. Later reads and model responses are outside the measurement. Each mode uses the same uncompressed baseline. Keep the three suites separate.

**절감률**은 첫 출력 토큰 합계를 원문 토큰 합계로 나눈 뒤 1에서 빼고 백분율로 바꿉니다. 합산한 다음 반올림합니다. 표준 출력과 표준 오류를 합쳐 토큰을 세며 복원 ID를 포함합니다. 나중에 다시 읽은 토큰과 모델 응답은 제외합니다. 기본 모드와 outline의 원문은 동일합니다. 세 묶음의 측정 조건이 다르므로 각각 집계합니다.

## 2. Prepare a local rerun · 재실행 준비

You need an existing local AlPress CLI 0.3.0 executable for steps 2–5. This benchmark repository does not distribute the CLI. Set `ALPRESS` to the full path. Git, grep, Cargo and rustc are needed for the command suite. Installing the tokenizer and its first vocabulary download need network access unless cached. Running the tests makes no model requests.

2~5단계는 AlPress CLI 0.3.0 실행 파일이 있는 환경에서 진행합니다. 이 벤치마크 저장소에는 실행 파일을 포함하지 않았습니다. `ALPRESS`에 절대 경로를 넣으세요. 명령 실행에는 Git, grep, Cargo, rustc를 사용합니다. 토크나이저와 어휘 파일을 처음 받을 때 인터넷 연결이 필요할 수 있습니다. 모델을 호출하지 않습니다.

```sh
export ALPRESS=/absolute/path/to/alpress
"$ALPRESS" --version
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p rerun
```

Recorded on 2026-12-20 KST · Intel Mac (x86_64) · Apple Git 2.50.1 · BSD grep 2.6.0-FreeBSD · Rust/Cargo 1.100.1 · Python 3.13.1 · tiktoken 0.14.0 · `o200k_base`. macOS ZIP SHA-256 · `ceed31cc764a5c2fa3a0ed113a45a22b82cf0eb601f65efbb8f6ad94d50c88a5`.

## 3. Terminal commands · 명령 60건

```sh
python tools/commands.py --binary "$ALPRESS" --output rerun/commands.csv
python tools/commands.py --binary "$ALPRESS" --pipe --output rerun/pipe.csv
```

The script creates temporary Git repositories, commits generated files with a fixture identity, runs system tools and removes its workspaces. Outputs use new files to protect existing runs. It invokes Cargo offline with one deliberate test failure per project. The two modes run in seeded random order five times per case. One raw command supplies the baseline. Reported output and time are medians. Timing includes command execution under `run`, or just the CLI with pre-recorded input under `pack`. Runtime, test thread IDs, tool versions and Git output formatting can change measurements.

임시 저장소에서 생성한 파일만 커밋하며 기존 프로젝트에는 쓰지 않습니다. 결과 파일은 새 경로에만 만듭니다. Cargo는 오프라인으로 실행하며 테스트 하나가 의도적으로 실패합니다. 사례마다 원문을 한 번 수집하고 두 모드를 시드로 정한 순서에 따라 각각 5회 실행합니다. 첫 출력 토큰과 시간은 중앙값입니다. `run`은 원래 명령의 실행 시간을 포함합니다. `pack`은 이미 모은 입력을 처리합니다. 실행 시간, 테스트 스레드 번호, 도구 버전, Git 출력 양식에 따라 수치가 달라질 수 있습니다.

| Set | Sizes · 크기 | Seed · 시드 | Target position · 검색 위치 |
|---|---|---|---|
| A | 20, 45, 70, 95, 120, 145 | 12192026 + i | 50% |
| B | 23, 42, 67, 98, 123, 142 | 20261220 + i | 7%, 76%, 15%, 93%, 33%, 57% |

`i` runs from 0 to 5. Target positions use floor division. A Git diff changes one line. We check the edited variable and both values, an older commit subject, a changed filename and branch, search names and line numbers, and the failing test name and error. The expected command exit is 101 for Cargo and 0 for the others. With `pack` the expected filter exit is 0. For the first repetition, a printed replay ID triggers a byte check against stdout or the piped input. For separate Cargo runs we check failure text because runtime and thread IDs vary.

`i`는 0부터 5까지이며 위치 계산에서 소수점 이하는 버립니다. Git diff는 한 줄만 변경합니다. 변수명과 수정 전후 값, 과거 커밋 제목, 변경 파일명과 브랜치, 검색 결과의 이름과 줄 번호, 실패 테스트 이름과 오류를 확인합니다. Cargo는 종료 코드 101, 나머지 명령과 `pack`은 0을 기대합니다. 첫 실행에 복원 ID가 있으면 원래 표준 출력이나 파이프 입력과 바이트를 대조합니다. 별도로 실행한 Cargo는 실행 시간과 스레드 번호가 달라질 수 있어 실패 문구를 확인합니다.

## 4. Fixed outputs · 고정 출력 100개

The external [source repository](https://api.github.com/repositories/1139971460) is pinned to a commit. The following downloads Git objects and restores only `tests/fixtures` into a new directory. It executes no code from that repository. Its original files are subject to the source project's terms. This repository stores the selection and fingerprints only.

외부 자료의 출처와 커밋을 고정했습니다. 아래 명령은 새 폴더에 Git 객체를 받은 뒤 `tests/fixtures`만 꺼냅니다. 외부 저장소의 코드는 실행하지 않습니다. 원문에는 출처의 이용 조건이 적용됩니다. 이곳에는 파일 목록과 해시, 측정값만 담았습니다.

```sh
source_url=$(python3 -c 'import json, urllib.request as u; print(json.load(u.urlopen("https://api.github.com/repositories/1139971460"))["clone_url"])')
revision=b3693b49c56ce2bf8d6529600a8a586345a6f226
git init -q fixtures-source
git -C fixtures-source fetch -q --depth 1 "$source_url" "$revision"
git -C fixtures-source restore --source="$revision" --worktree -- tests/fixtures
python tools/fixtures.py --binary "$ALPRESS" --fixtures fixtures-source/tests/fixtures
```

[Marker rules](tools/fixtures.py) check distinct added and removed diff lines excluding file headers, selected pytest error and source lines, and diagnostic strings with occurrence counts for other tools. Text matching normalizes ANSI color codes and CRLF. Byte checks operate on the unmodified input. Eight files have zero markers. All 100 still have their hashes and token counts checked. Files that changed must replay byte for byte.

[검사 규칙](tools/fixtures.py)은 파일 머리글을 제외한 diff 추가·삭제 줄, pytest 오류와 소스 위치, 기타 도구의 진단 문구와 등장 횟수를 확인합니다. 문구 비교 시 ANSI 색상 코드와 줄바꿈을 정규화합니다. 바이트 검사는 원본 그대로 수행합니다. 지정 문구가 없는 8개를 포함해 100개 모두 입력 해시와 토큰 수를 대조하고, 압축한 경우 원문을 복원해 대조합니다.

## 5. Generated examples · 합성 예제 30개

```sh
python examples/showcase.py --binary "$ALPRESS" --tokens
python examples/showcase.py --binary "$ALPRESS" --show Gradle
```

The generator provides finite text streams. It never starts a build, deploys infrastructure or launches GPU jobs. Inspect [cases.py](examples/cases.py) for the exact strings checked.

[생성기](examples/cases.py)는 유한한 텍스트를 만들어 입력합니다. 실제 빌드, 인프라 배포, GPU 작업을 실행하지 않습니다. 각 예제에서 검사할 문구도 확인할 수 있습니다.
