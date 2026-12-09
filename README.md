# WheelWitness
[![CI](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/check.yml/badge.svg)](https://github.com/miriyaladhanwinn/wheelwitness/actions/workflows/check.yml) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/LICENSE)
![WheelWitness demo: catching a release regression](https://raw.githubusercontent.com/miriyaladhanwinn/wheelwitness/main/demo/demo.gif)

**Catch release regressions in the Python wheels your users will actually install.** Compare the last published wheel with a candidate wheel in CI. WheelWitness flags dropped Python targets, compatibility tags, CLI or plugin entry points, extras, and typing markers. It never imports, installs, extracts, or runs the compared wheels.

## See it catch a real release regression

A macOS ARM64 wheel for MLX shipped without eight type-stub files even though it still contained `py.typed`. WheelWitness blocked the affected wheel and passed the repaired wheel under the default policy. [Replay the public artifacts with verified checksums](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/public-releases.md).

- **Try it on your release:** [Run one comparison in report-only mode](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/maintainer-pilot.md). Keep your usual install tests and enable blocking only after your team reviews the findings.
- **Verify maintenance:** [Read what changed](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CHANGELOG.md), [inspect the cross-platform CI run](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/47628858250), or [contribute a reproducible wheel pair](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md).
- **Evidence status:** The MLX and Hassette cases are our own historical replays, not independent adoption. If you use the check on a release, a public workflow, release note, or issue comment is the most useful way to show what happened.

## Why compare wheels?

Source review answers “what changed in Git?” Artifact review answers “what did the build actually ship?” The two are not always the same. An omitted CLI entry point or missing `py.typed` can survive a code review and still disrupt users.

WheelWitness is an offline release gate, not an API-diff browser, dependency resolver, vulnerability scanner, or substitute for installation tests. It takes pre-existing local artifacts so that the exact same inputs can be reviewed and replayed in a restricted CI job. The runtime has one dependency, PyPA’s `packaging`, for PEP version, requirement, and wheel-tag parsing.

## How it differs

- **vs `twine check`:** twine validates that metadata renders on PyPI. WheelWitness compares two built wheels and flags what changed between releases.
- **vs installing the candidate and running tests:** install tests prove the new wheel works. WheelWitness proves it still ships what the last release shipped.
- **vs `cibuildwheel` and other build tooling:** builders produce wheels. WheelWitness gates them before publish.
- **vs API-diff tools (e.g. `griffe`):** those diff source-level APIs. WheelWitness diffs the shipped artifact — tags, entry points, extras, typing markers — without importing any code.

## Quick start

Use Python 3.10+ and install from a checkout:

```sh
python -m pip install .
wheelwitness dist/old.whl dist/new.whl --python 3.10 --python 3.11 --python 3.12 --format markdown
```

The real filenames must follow wheel filename conventions. With the included reproducible example:

```sh
python demo/make_wheels.py demo-out
wheelwitness demo-out/demo-1.0-py3-none-any.whl demo-out/demo-1.1-py3-none-any.whl --python 3.10 --python 3.11
```

The demo intentionally exits **1**: the candidate drops a Python target, removes the `demo` CLI entry point, drops an extra, and omits the typing marker. A change in required dependencies is reported for review, not guessed to be breaking.

For CI logs, `--quiet` (text only) prints a one-line summary and any findings that block the release. To keep a full text, JSON, or Markdown report as a CI artifact, use `--output report.md` with the matching `--format`. Choose a new filename: WheelWitness never overwrites an existing path. The flags are alternatives, not used together.

[Fix common exit-code 2 errors](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md#troubleshooting-exit-code-2).

## Require files even if an older release already omitted them

A diff can’t flag a file missing from both wheels. Name the exact installed files your release must include:

```sh
wheelwitness dist/old.whl dist/new.whl \
  --require-path pkg/templates/report.html \
  --require-path pkg/templates/report.css
```

In the GitHub Action, supply them as a multiline input:

```yaml
required-paths: |
  pkg/templates/report.html
  pkg/templates/report.css
```

Use case-sensitive installed paths with forward slashes, not source-tree paths or glob patterns.
Missing files are policy failures (`required-path-missing`). Report-only mode still reports the failures without blocking; invalid paths still fail the step.
See the [ThreeWToolkit replay](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/threewtoolkit-replay.md) for a real-world example.

## Release policy

| Finding | Default outcome |
|---|---|
| Dropped wheel tag, sampled Python target, entry point, extra, typing marker, or type stub | Fail |
| Opt-in required file missing from the candidate | Fail |
| Changed Python specifier, entry destination, requirement expression, removed installed path, or generated asset filename rotation | Warn |
| Unchanged or decreasing version | Warn |
| Invalid wheel, different distribution, or no overlapping wheel tag | Error |

Exit codes: **0** passed policy, **1** unwaived policy findings block release, **2** invalid input or comparison. `--strict` also fails on warnings. Use `--format json` for a versioned schema or `--format markdown` for a human review summary. Reports omit direct dependency URLs and generic file contents. They still include metadata such as installed paths and entry point destinations; review reports before publishing them from private wheels.

The default Python matrix samples 3.8.0 through 3.15.0. Supply explicit `--python MAJOR.MINOR.PATCH` targets for the versions you actually support, especially patch-specific support. Compare wheels from the same distribution and platform variant. Compare **every** release-matrix variant separately if you ship multiple artifacts. Absence of a finding does not prove compatibility, binary ABI stability, or package integrity.

Matched JS/CSS filename changes under an `assets/` directory are grouped into one warning per directory only when the logical name and extension match one-to-one. Unmatched or ambiguous removals remain separate. This does not check the files' contents or validate that links still work. Use `--show-asset-paths` to see every removed filename. `--strict` still treats the grouped warning as a warning.

## Intentional breaking changes

Use an exact, dated waiver rather than ignoring a whole category:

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

Pass `--waivers path.json`. Waived findings stay visible. Expired waivers do not suppress findings; unused waivers are flagged for cleanup. Supply `--as-of YYYY-MM-DD` when replaying CI reports. Waivers are inclusive through their expiry date.

## GitHub Actions

[Try the reusable check on one release](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/maintainer-pilot.md). Start in report-only mode and switch on enforcement when the findings match what your team wants to gate.

## Maintainer workflow

1. Record the exact last release artifact (and independently verify its provenance).
2. Build candidate wheels using your normal pipeline. Compare each platform pair.
3. Review warnings, fix accidental breakage, and document intentional exceptions.
4. Run real installation and runtime tests as before.

See [the GitHub Actions example](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/release-gate.yml), [contributing guide](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CONTRIBUTING.md), and [first release notes](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/CHANGELOG.md). Project code is [MIT-licensed](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/LICENSE).

## Real release replay

[Reproduce the MLX missing-stubs regression](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/public-releases.md) using three checksum-verified PyPI wheels. WheelWitness blocks the affected release and permits the repaired release under the default policy. This is a historical replay, not a claim that the MLX project uses WheelWitness.

[See the Hassette release replay](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/hassette-replay.md) for a documented intentional rename and a concrete example of why report noise matters.
