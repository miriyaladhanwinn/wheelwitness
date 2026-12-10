# Changelog

## 0.1.4 (unreleased)

- Add text-only `--quiet` for CI and `--output` for saving full reports without overwriting existing files.
- Cover version decreases as warnings; document how to resolve incompatible wheel pairs.
- Keep the installed CLI version aligned with distribution metadata.
- Based on ideas and examples from [md1qamar](https://github.com/md1qamar) ([#7–#10](https://github.com/miriyaladhanwinn/wheelwitness/pulls?q=is%3Apr+author%3Amd1qamar)) and [Abdulrehman1978](https://github.com/Abdulrehman1978) ([#11](https://github.com/miriyaladhanwinn/wheelwitness/pull/11)).

## 0.1.3

- Add opt-in required candidate file checks to the CLI and GitHub Action, including files missing from both releases.

- Add native report-only mode to the GitHub Action: keep policy findings visible without blocking the workflow, but still fail on invalid inputs. Enforcement remains the default.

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
