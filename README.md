# WheelWitness

[![PyPI version](https://img.shields.io/pypi/v/wheelwitness?color=2854d7)](https://pypi.org/project/wheelwitness/) [![Tests](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/check.yml) [![Public wheel replays](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/replay.yml/badge.svg?branch=main)](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/replay.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/downloads/) [![MIT license](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/LICENSE)

**Catch a missing platform build, CLI command, type stub or data file before publishing a Python release.** WheelWitness compares two wheels or two directories of wheels. It reads local archives offline, without installing, importing, extracting or executing their contents.

[**Try it in your browser**](https://miriyaladhanwinn.github.io/wheelwitness/) · [Compare your own wheels](https://miriyaladhanwinn.github.io/wheelwitness/#local) · [Install the CLI](#quick-start) · [Set up GitHub Actions](#github-actions)

Start with [eight missing type stubs in MLX](https://miriyaladhanwinn.github.io/wheelwitness/#mlx), then switch to the repaired wheel. The public examples are saved reports. **My wheels** runs the released Python checker on your device and generates a report-only CI step. Your files stay in the browser. [Privacy and limits](https://miriyaladhanwinn.github.io/wheelwitness/about.html)

**Already publish to PyPI?** [Enter your package name](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html) and select **Preview latest two** to compare the two highest stable versions with wheels. Check the tags, then choose whether to inspect the files. Copy a GitHub Actions step for your next build or [repeat this comparison in a fork](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#repeat-a-browser-check). Shared links and saved workflow inputs keep the exact versions you checked.

A build matrix can finish green even when a job disappears. If last week's release included a Linux ARM64 wheel and today's build produces only Windows, checking the Windows pair alone misses the gap.

```sh
wheelwitness --matrix previous/ candidate/ --quiet
```

```text
FAIL wheel-tag-removed cp312-cp312-manylinux_2_28_aarch64: no candidate advertises this tag from demo-1.0-cp312-cp312-manylinux_2_28_aarch64.whl
WheelWitness: FAIL (1 blocking)
```

[How five wheels lost two compatibility tags](https://miriyaladhanwinn.github.io/wheelwitness/wheel-tags.html) · [Read the matrix rules](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/matrix.md) · [Replay public releases](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/README.md)

## What it catches on published wheels

WheelWitness ran these historical checks on public files. They demonstrate tool behavior and provide no evidence of upstream adoption or endorsement.

| Release | What the archives showed | Reproduce |
|---|---|---|
| Autobahn 25.12.2 → 26.6.1 → 26.7.1 | Two, one, then zero missing required Linux ARM64 tags for standard CPython 3.12 and 3.14. A free-threaded build has a different ABI. | [Tag coverage](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/autobahn-replay.md) |
| MLX 0.32.0 → 0.32.1 | Eight type stubs disappeared while `py.typed` remained. All eight returned in the next wheel. | [Type stubs](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/public-releases.md) |
| ThreeWToolkit 3.2.1 → 3.4.0 | Two required report files were missing across three releases. A normal diff alone passed. | [Required files](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/threewtoolkit-replay.md) |
| EyeDentify3D 1.0.7 → 1.0.8 | Three model files disappeared. Requiring the paths turned those warnings into blockers. | [Check all three files](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#check-several-model-files-together) |
| Hermes Agent 0.15.0 → 0.16.0 | A check against the later manifest list found 72 missing plugin manifests in 0.15.0. A separate extra removal still needed review. | [Manifests](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/hermes-manifests-replay.md) |
| Hassette 0.68.0 → 0.69.0 | Grouping 77 matching asset rotations reduced 88 warnings to 12 and kept six cache-file removals visible. | [Review noise](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/hassette-replay.md) |

[Replay 35 wheels from 19 releases](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/README.md) or [see the CI results](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/replay.yml?query=branch%3Amain). The optional replay script checks each download's size and SHA-256, then checks specific findings and controls.

## Quick start

Install from [PyPI](https://pypi.org/project/wheelwitness/) in a Python 3.10+ virtual environment.

```sh
python -m pip install wheelwitness
wheelwitness --version
```

**Try it without a checkout.** In an empty directory, download two small wheels and check that the candidate ships its typing marker. This example exits **0**.

```sh
python -m pip download --no-deps --only-binary=:all: packaging==25.0 -d previous
python -m pip download --no-deps --only-binary=:all: packaging==26.0 -d candidate
wheelwitness --matrix previous candidate --require-path packaging/py.typed --quiet
```

[Run this check in a browser](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=packaging&before=25.0&after=26.0&path=packaging%2Fpy.typed) or [see why the path matters](https://miriyaladhanwinn.github.io/wheelwitness/py-typed.html). The example uses one universal wheel per release. For platform-specific builds, a normal pip download picks a compatible wheel for one environment. Use all artifacts from your build or the [public baseline Action](#github-actions) to check the full matrix.

**Run once with uv or pipx.** After downloading the two wheels above, choose one command to run the same check in an isolated environment. The runner fetches WheelWitness and its dependencies if needed.

```sh
uvx wheelwitness@0.1.5 --matrix previous candidate --require-path packaging/py.typed --quiet
pipx run --spec wheelwitness==0.1.5 wheelwitness --matrix previous candidate --require-path packaging/py.typed --quiet
```

For a version-pinned install use `python -m pip install wheelwitness==0.1.5`. See the [release files](https://github.com/miriyaladhanwinn/wheelwitness/releases) and [verification instructions](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/maintenance.md#verify-a-release).

<details>
<summary>Install the hash-pinned 0.1.5 wheel from GitHub</summary>

```sh
python -m pip install "https://github.com/miriyaladhanwinn/wheelwitness/releases/download/v0.1.5/wheelwitness-0.1.5-py3-none-any.whl#sha256=e1b2e820cde77bc9039959802c1b54fb84bbda7d7d9e7c8ae8e7e66201facc02"
```

</details>

### Run the examples from source

For the demo fixtures and historical replays, use a checkout. The older `v0.1.3` tag predates matrix mode.

```sh
git clone https://github.com/miriyaladhanwinn/wheelwitness.git
cd wheelwitness
python -m pip install .
python demo/make_matrix.py matrix-demo
```

The first comparison deliberately exits **1** for a missing Linux ARM64 build. Run the second command separately to check the repaired release. It exits **0**.

```sh
wheelwitness --matrix matrix-demo/previous matrix-demo/candidate --quiet
wheelwitness --matrix matrix-demo/previous matrix-demo/repaired --quiet
```

For one pair, keep the original filenames and compare matching platform variants. This demo drops support for Python 3.10, a command, an extra and a typing marker.

```sh
python demo/make_wheels.py demo-out
wheelwitness demo-out/demo-1.0-py3-none-any.whl demo-out/demo-1.1-py3-none-any.whl --python 3.10 --python 3.11
```

<details>
<summary>Watch the single-wheel demo</summary>

![WheelWitness reporting a release regression](https://raw.githubusercontent.com/miriyaladhanwinn/wheelwitness/main/demo/demo.gif)

</details>

## Require files and platforms

When a file or wheel is absent from **both** releases, declare the requirement explicitly. [Try a missing HTML template](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=threewtoolkit&before=3.3.0&after=3.4.0&path=ThreeWToolkit%2Freports%2Fhtml%2Freport_template.html) and compare again with the required file cleared.

Use one flat directory per release, one distribution and version per directory, and one build per expanded compatibility tag.

```sh
wheelwitness --matrix previous/ candidate/ \
  --require-tag cp312-cp312-manylinux_2_28_aarch64 \
  --require-tag cp312-cp312-win_amd64 \
  --require-path pkg/templates/report.html \
  --format json --output report.json
```

- `--require-tag` checks an exact advertised tag anywhere in the candidate matrix. Use one expanded tag per flag.
- `--require-path` checks a case-sensitive installed file in **each** candidate, including new builds. It also works in pair mode. Use forward slashes and exact names.
- `--python` samples `Requires-Python` changes on matched wheels. It does not test whether pip can resolve a wheel for a given environment.

The [matrix guide](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/matrix.md) explains compressed tags, split and merged wheels, scoped waivers and the JSON format.

## Share checks in pyproject.toml

With WheelWitness 0.1.5 or newer, keep required files, tags and supported Python versions in one reviewed table. This example uses the two wheels from the [quick start](#quick-start).

You can also [generate a table from a browser check](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/configuration.md#start-from-a-browser-check). Open the GitHub Actions section of your result and select **Keep these checks in pyproject.toml**.

```toml
[tool.wheelwitness]
required-paths = ["packaging/py.typed"]
required-tags = ["py3-none-any"]
python-targets = ["3.11", "3.12"]
strict = false
```

```sh
wheelwitness --matrix previous candidate --config pyproject.toml
```

The checker reads a file only when you select it. Extra flags add requirements. Strict mode applies if either source enables it. Use `config: pyproject.toml` in a GitHub Actions step to run the same policy. The [configuration guide](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/configuration.md) includes a passing check and a deliberate failure.

## GitHub Actions

If your last release is on PyPI, add this step after your build in a job with read-only permissions. Replace `packaging==25.0` with your public project and its exact previous version. Put all wheels for the new release in `dist/`.

```yaml
- name: Compare wheel releases
  id: wheels
  uses: miriyaladhanwinn/wheelwitness@68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9
  with:
    pypi-baseline: "packaging==25.0"
    candidate: dist
    report-only: "true"
```

The [pinned Action](https://github.com/miriyaladhanwinn/wheelwitness/tree/68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9) verifies the public baseline against the sizes and SHA-256 values listed by PyPI. Candidate wheels stay on the runner. To compare two staged directories, replace `pypi-baseline` with `baseline: previous` and `matrix: "true"` on separate lines.

Open the job summary to see the findings. `steps.wheels.outputs.exit-code` keeps the real result. Report-only mode lets a policy failure through while still failing on invalid input or failed downloads. Remove `report-only` to enforce the policy.

[Try a manual workflow on one pair](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/maintainer-pilot.md) or [add required tags, paths and an expiry date](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/matrix.md#action-inputs). The Action sets up Python and installs WheelWitness. Comparisons on staged files run offline.

## Release policy

| Exit | Meaning | Examples |
|---|---|---|
| **0** | Pass | No unwaived blockers. Warnings remain visible. |
| **1** | Policy failure | Lost tag, sampled Python target, CLI or plugin entry point, extra, `py.typed` marker or `.pyi` stub. Also applies to missing required files or tags. |
| **2** | Input error | Invalid wheel, different project, disjoint tags in pair mode, empty directory, mixed versions or ambiguous builds in matrix mode. |

Warnings include a changed Python specifier, entry-point destination or dependency expression, removed ordinary file, generated asset rotation, non-increasing version and stale waiver. Use `--strict` to make unwaived warnings block a release too.

- The default Python samples are 3.8.0 through 3.15.0. Repeat `--python MAJOR.MINOR.PATCH` for patch-specific support. [See how an intentional support change affects two policies](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#review-an-intentional-python-support-change).
- `--quiet` prints only blocking findings and a text summary. Use `--format markdown` for review or `--format json` for structured output. `--output FILE` writes a full report to a new path and cannot be combined with `--quiet`.
- Matching JS/CSS hash rotations under `assets/` are grouped only when logical name and extension match one-to-one. Use `--show-asset-paths` to see every removal.
- Reports omit direct dependency URLs. Installed paths, entry-point destinations and waiver reasons can be sensitive. Review reports before sharing.

## Intentional breaking changes

Use `--waivers path.json` for a specific rule and subject. Copy the subject from the JSON report, including its tag prefix for a matrix content finding.

```json
{
  "waivers": [
    {
      "rule": "entry-point-removed",
      "subject": "console_scripts:demo",
      "reason": "Replacement documented in the migration guide",
      "expires": "2027-03-31"
    }
  ]
}
```

Waived findings remain visible through the expiry date, inclusive. Expired waivers stop suppressing findings. Unused waivers produce warnings. `--as-of YYYY-MM-DD` reproduces an earlier decision. Leave it unset in a live gate to use the current UTC date.

## Where it fits

Run WheelWitness after the build and before publication. Keep metadata checks, installation tests, downstream type checks and runtime smoke tests. A matching tag or file path alone cannot prove binary compatibility, correct contents, integrity or runtime behavior. The checker uses PyPA's `packaging`. Python 3.10 also needs the `tomli` backport, which pip installs automatically.

## Help improve release checks

If a check helped with a release or raised a false alarm, [tell us which rule mattered](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md). Public links are optional. To work on a change, see [first contributions](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md#first-contributions) or [open starter issues](https://github.com/miriyaladhanwinn/wheelwitness/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

[Contribute a case](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md) · [Troubleshoot exit 2](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md#troubleshooting-exit-code-2) · [Changelog](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CHANGELOG.md) · [Security policy](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/SECURITY.md) · [MIT license](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/LICENSE)
