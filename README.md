<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./brand/alpress-wordmark-dark.svg">
  <img src="./brand/alpress-wordmark.svg" alt="AlPress" width="238">
</picture>

[한국어](README.ko.md) · [Reproduce](REPRODUCE.md) · [Data](results/) · [CLI guide](https://alprouter.com/en/docs/alpress#cli)

# AlPress CLI 0.3.0 benchmarks

AlPress shortens terminal output before a coding agent reads it. In **60 command cases** across 12 generated projects, the default view cut the first output from 70,888 to **23,504 tokens (66.84%)**. The optional `--outline` view sent **17,797 tokens (74.89%)**.

Most of the extra savings came from `grep`. If you need to locate a declaration, a line number and name may be enough. To inspect the assigned value or a Git commit ID, use the default view or retrieve the original.

| Workload | Cases | Original tokens | First output | Reduction | Checks |
|---|---:|---:|---:|---:|---|
| [Commands · default](results/commands.csv) | 60 | 70,888 | 23,504 | **66.84%** | 60/60 passed |
| [Same commands · outline](results/commands.csv) | 60 | 70,888 | 17,797 | **74.89%** | 60/60 passed |
| [Fixed outputs · default](results/fixtures.csv) | 100 | 26,919 | 14,526 | **46.04%** | 586/586 markers |
| [Generated examples · default](results/examples.md) | 30 | 18,217 | 3,197 | **82.45%** | 81/81 markers |

Each workload answers a different question. The command rows use the same inputs. We count `o200k_base` tokens in the first output, including replay IDs. Opening the original adds tokens. The figures describe these test inputs and do not predict a bill or model accuracy.

## Where does outline help?

Each command ran in 12 temporary repositories. Each case passed its literal marker and expected exit checks in all five repetitions per mode. One Cargo test in each project deliberately fails.

| Command | Original | Default | Reduction | Outline | Reduction |
|---|---:|---:|---:|---:|---:|
| `cargo test` | 12,350 | 1,412 | 88.57% | 1,412 | 88.57% |
| `git diff` | 2,255 | 578 | 74.37% | 578 | 74.37% |
| `git log` | 17,662 | 4,210 | 76.16% | 3,104 | 82.43% |
| `git status` | 15,793 | 5,924 | 62.49% | 5,924 | 62.49% |
| `grep` | 22,828 | 11,380 | 50.15% | 6,779 | 70.30% |
| **Total** | **70,888** | **23,504** | **66.84%** | **17,797** | **74.89%** |

- **Set A** kept the search target in the middle. Default reduced 35,422 tokens to 11,704 (66.96%) and outline to 8,852 (75.01%).
- **Set B** changed project sizes, random seeds and target positions. Default reduced 35,466 tokens to 11,800 (66.73%) and outline to 8,945 (74.78%).
- **Timing** includes the child command. The median of the 60 case medians was 28.70 ms by default and 28.84 ms with outline. [Replaying set A through `pack`](results/pipe.csv) took 4.75 and 4.77 ms respectively. This cross-check reuses 30 cases and contributes no extra rows to the headline totals.

## What survived on fixed logs?

| Tool | Files | Original | First output | Reduction | Markers | Exact replays |
|---|---:|---:|---:|---:|---:|---:|
| Git diff | 32 | 5,148 | 1,800 | 65.03% | 79/79 | 29 |
| pytest | 37 | 9,113 | 3,038 | 66.66% | 204/204 | 37 |
| CTest | 13 | 3,668 | 2,682 | 26.88% | 129/129 | 6 |
| Gradle | 6 | 1,955 | 1,289 | 34.07% | 28/28 | 4 |
| Maven | 12 | 7,035 | 5,717 | 18.73% | 146/146 | 9 |
| **Total** | **100** | **26,919** | **14,526** | **46.04%** | **586/586** | **85** |

The marker rules selected error text, source locations, changed lines and build diagnostics in 92 files. All 586 checks passed. Eight files had no selected markers. These checks cover only the selected strings. The CLI restored all 85 changed outputs byte for byte. The other 15 passed through unchanged. We used these fixtures during development.

The 30 [synthetic examples](results/examples.md) deliberately include repetitive output. All 27 changed outputs replayed exactly. The metrics, JSON and short examples passed through unchanged. See [the generator](examples/cases.py) for the full inputs.

## Verify the published numbers

Run this from the repository root with Python 3.10 or newer. It requires only the standard library.

```sh
python3 tools/verify.py
```

[Reproduction instructions](REPRODUCE.md) include the environment, per-case data, input fingerprints and scripts to rerun the checks with a local AlPress CLI 0.3.0. This repository distributes the measurements and benchmark tools. The CLI executable and the external fixture texts are separate inputs.

Measured on 20 December 2026 KST by the [AlPress team](https://alprouter.com/en/addons/alpress) on an Intel Mac. No customer logs or model API calls were used. [Apache-2.0](LICENSE) covers the benchmark code in this repository.
