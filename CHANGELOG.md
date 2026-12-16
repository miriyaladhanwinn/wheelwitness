# Changelog

## Unreleased

- [Choose Python versions to sample](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#review-an-intentional-python-support-change) in a public trial. Shared links, fork workflows and generated policies keep the same choices.
- [Preview two public releases from a project name](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#how-the-latest-pair-is-chosen). The optional lookup chooses stable wheel releases and pins the selected versions in shared links and workflow inputs.

- Check several files and tags in the [public browser trial](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#check-several-model-files-together). Share all requirements through a link, a workflow input file or a project policy. The replay suite now checks the three missing EyeDentify3D model files.
- See startup progress in the browser and cancel a comparison without losing your current inputs.

- Repeat a [browser comparison in a fork](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md#repeat-a-browser-check) with a reviewed JSON file. The trial keeps the inputs, verified wheel manifest and complete result together for seven days.
- Opt into a full JSON report in the Action with `save-report: "true"`. The `report-path` output points to a new temporary file for subsequent steps. The Action itself does not upload reports.

- Copy a [shared policy](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/configuration.md#start-from-a-browser-check) and its matching report-only GitHub Actions step after comparing local or public wheels in the browser. Both views use the verified 0.1.5 wheel.

## 0.1.5 (2026-12-14)

- Keep required files, platform tags, Python targets and strict mode in a [shared project policy](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/configuration.md). Pass `--config pyproject.toml` locally or `config: pyproject.toml` to the Action. A file is read only when explicitly selected. Additional CLI or Action requirements combine with the file.
- Show the effective required paths and strict setting in configured reports. An invalid configuration stops the check with exit 2, including report-only jobs.
- Verify WheelWitness's own release with the checked-in policy and the hash-pinned 0.1.4 wheel. Python 3.10 installs the Tomli backport. Python 3.11 and newer use the standard library.
- Install from [PyPI](https://pypi.org/project/wheelwitness/) and [check a typing marker](https://miriyaladhanwinn.github.io/wheelwitness/py-typed.html) without a source checkout.

- Compare a directory of new wheels to an exact public release using the [GitHub Action](https://github.com/miriyaladhanwinn/wheelwitness#github-actions). The optional `pypi-tag` filter limits the baseline download. Local comparisons still work without a public release.
- Require a file or platform in the public browser trial. [Check for a missing template](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=threewtoolkit&before=3.3.0&after=3.4.0&path=ThreeWToolkit%2Freports%2Fhtml%2Freport_template.html), share the inputs and copy a pinned report-only step for the next build.

- [Preview the files for PyPI](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/maintenance.md#preview-files-for-pypi). Manual runs with an exact version now reuse the signed GitHub release when present and stop if verification fails.
- [Preview two public PyPI releases](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html) by filename tags. Check contents after confirming the download, save the manifest and share a link to the versions. The separate local file page stays offline with respect to PyPI.
- Inspect matched wheel counts and added, removed and required tags in the browser. [Compare two five-wheel builds](https://miriyaladhanwinn.github.io/wheelwitness/wheel-tags.html) that target different CPython 3.14 ABIs.
- Try four public release examples and compare local wheels in a [browser](https://miriyaladhanwinn.github.io/wheelwitness/). Export JSON or a report-only GitHub Actions step. The browser identifies the release it runs in its version label.
- Compare two versions of a public PyPI project from a fork or checkout with the [optional trial helper](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/pypi-trial.md). Save the verified input manifest and rerun the comparison offline.

## 0.1.4 (2026-12-13)

- Compare complete wheel directories with `--matrix`. Check exact tag losses across split and merged wheels, and require explicit platform builds with `--require-tag`.
- Scope content waivers to matched tags. Check required paths on every candidate, including new variants.
- Add `matrix`, `required-tags` and `as-of` to the GitHub Action. Keep large summaries within GitHub's limit and preserve real exit codes in report-only mode.
- Verify 33 public wheels from 17 releases across five projects with [online and offline replays](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/demo/README.md).
- Test the installed checker against a wheel rebuilt from v0.1.3, run tests from the source archive, and extend CI through Python 3.15.
- Preserve policy exit codes when a redirected console cannot display Unicode report text.
- Require exact installed files with `--require-path` or the Action's `required-paths`, including paths absent from both releases ([#2](https://github.com/miriyaladhanwinn/wheelwitness/pull/2)).
- Add text-only `--quiet` for CI and `--output` for saving full reports without overwriting existing files.
- Cover version decreases as warnings; document how to resolve incompatible wheel pairs.
- Keep the installed CLI version aligned with distribution metadata.

Thanks to [md1qamar](https://github.com/miriyaladhanwinn/wheelwitness/pulls?q=is%3Apr+author%3Amd1qamar) for proposals covering troubleshooting, version warnings and CLI reporting, [Abdulrehman1978](https://github.com/miriyaladhanwinn/wheelwitness/pull/11) for the file-output proposal and [diversfn](https://github.com/miriyaladhanwinn/wheelwitness/pull/12) for proposing a version-decrease regression test. The maintainer implementation landed in [#13](https://github.com/miriyaladhanwinn/wheelwitness/pull/13).

## 0.1.3

- Add native report-only mode to the GitHub Action. Keep policy findings visible without blocking the workflow and still fail on invalid inputs. Enforcement remains the default.

## 0.1.2

- Add a reusable GitHub Actions release check and a one-release pilot guide.
- Verify pass, fail, and invalid-input outcomes and the rendered action summary.

## 0.1.1

- Group matching generated JS/CSS filename rotations into one warning per assets directory instead of one warning per file.
- Preserve separate unmatched removals and all hard policy findings. Restore per-path detail with `--show-asset-paths`.
- Document the before/after replay on original published Hassette wheels.

## 0.1.0

- Compare wheel tags, sampled Python support, CLI/plugin entries, extras, typing markers and stubs, dependencies, and installed paths.
- Provide CI-oriented text, JSON v1, and Markdown output, direct-reference URL redaction, and exact-match expiring waivers.
- Validate filenames and internal metadata before comparison; no archive extraction or code import.
- Ship a reproducible before/after demo, CI example, offline test fixtures, and a checksum-pinned MLX replay.
