# Replay six packaging cases

[GitHub Actions results](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/replay.yml?query=branch%3Amain) · [Pinned PyPI URLs, sizes and SHA-256 values](wheels.lock.json) · [Replay code](replay.py)

These checks use **35 published wheels, 19 release versions and six projects**. They reproduce changes in public files. The counts describe the test inputs. They provide no evidence of adoption or endorsement.

| Project | Wheels | Versions | What the replay checks |
|---|---:|---:|---|
| [Autobahn](autobahn-replay.md) | 21 | 5 | Linux ARM64 coverage for standard CPython 3.12 and 3.14, plus a free-threaded ABI change |
| [MLX](public-releases.md) | 3 | 3 | The exact eight missing type stubs, the retained typing marker and the repaired release |
| [ThreeWToolkit](threewtoolkit-replay.md) | 3 | 3 | Two missing report assets on consecutive releases, with and without explicit requirements |
| [EyeDentify3D](pypi-trial.md#check-several-model-files-together) | 2 | 2 | Three model files changed from warnings to blockers when explicitly required |
| [Hermes Agent](hermes-manifests-replay.md) | 4 | 4 | A missing set of 72 plugin manifests, separately from a removed extra |
| [Hassette](hassette-replay.md) | 2 | 2 | The warning count before and after grouping asset changes and six retained cache-path warnings |

## Run from the checkout

Install WheelWitness in a virtual environment with `python -m pip install .`. Start with a small case.

```sh
python demo/replay.py --download --case mlx
```

```text
mlx: 3 verified wheels
  0.32.0: py.typed present, 8 missing stubs
  0.32.1: py.typed present, 0 missing stubs
Verified 3 wheels from 3 releases across 1 project.
```

Omit `--case` for the full suite (about 78 MiB). The optional download goes into temporary storage. Only this demo helper needs network access to fetch the selected files. WheelWitness itself reads local files.

```sh
python demo/replay.py --download
```

For an offline repeat, save the artifacts once to a **new** directory. Use the same `--case` on both commands if you downloaded only one project.

```sh
python demo/replay.py --download-to /path/to/new-wheel-cache
python demo/replay.py --wheel-dir /path/to/new-wheel-cache
```

Files are organized as `PROJECT/VERSION/FILENAME.whl`. The verifier checks exact size and SHA-256 before staging each file. It selects only pinned files from an offline cache. Nothing from the compared wheels is imported, installed or executed. The original published files remain on PyPI.

The helper exits 0 when every expected decision and diagnostic matches, including deliberately blocked releases. It exits 1 for an unexpected result, download failure or checksum mismatch. The [workflow](../.github/workflows/replay.yml) also compares the online and offline output byte for byte.

## Interpretation

The selection is deliberate. It covers known packaging cases and controls, including a case with no hard failures. It cannot estimate the frequency of packaging bugs, detection rates or downstream impact. Tag changes can be intentional, and the presence of a file alone says nothing about its correctness. Keep installation and runtime tests.
