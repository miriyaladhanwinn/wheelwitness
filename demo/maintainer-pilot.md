# Try WheelWitness on one release

Run this as a separate, manually triggered CI job for the first trial. It won't change your normal build, smoke tests, or publish workflow. Use read-only permissions (`contents: read`) and give it two existing wheel files: a verified wheel from the last release and a locally built candidate for the same package and platform. Keep their original filenames.

```yaml
- name: Check wheel release changes
  id: wheel-check
  uses: miriyaladhanwinn/wheelwitness@49ad53f334c199c0bfd3f1c19dfa6ffe7272e3a3
  with:
    baseline: dist/example-1.0-py3-none-any.whl
    candidate: dist/example-1.1-py3-none-any.whl
    python-targets: "3.10 3.11 3.12"
    report-only: "true"
```

This snippet pins the [exact commit verified on GitHub CI](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/47791399901). Review it before use. Replace the paths and Python targets for your project. Use a separate pair for each platform variant you want to cover. This pin supports the optional `required-paths` input; the older v0.1.3 tag does not. If your project ships templates, schemas, or bundled binaries, start by naming one or two exact installed paths.

## Run a standalone trial with any wheel pair

Use the [complete manual workflow](manual-wheel-pilot.yml) if you'd rather not edit your release job. It will not run on pushes or pull requests.

1. From a trusted run in your own repository, upload one Actions artifact containing the verified previous-release wheel and the candidate wheel at its root. Keep the original filenames and match the platform variant and distribution. Verify the baseline against the release's published checksum before uploading it; the trial downloads the Actions artifact but does not fetch wheels from PyPI, verify release checksums, or install either wheel.
2. Copy the example into `.github/workflows/` on your repository's default branch. Under **Actions → WheelWitness release trial → Run workflow**, enter the producer's run ID, the exact artifact name, and both filenames.
3. Optionally enter one exact required installed file, such as `my_package/templates/report.html`. Check the job summary even if the run passes. Keep your normal build, release, and installed-wheel tests unchanged.

If the producer job already has both verified wheels, add this step after it prepares them. Replace the two example filenames with yours. Upload just that pair, not the whole `dist/` directory.

```yaml
- name: Upload one wheel pair for the trial
  uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2
  with:
    name: wheel-pair
    path: |
      dist/example-1.0-py3-none-any.whl
      dist/example-1.1-py3-none-any.whl
    if-no-files-found: error
    retention-days: 7
```

On the completed producer run, confirm the `wheel-pair` artifact is listed. Enter the number after `/actions/runs/` from that run’s URL, not the artifact ID or job ID. If the artifact has expired, use a more recent producer run. The [cross-run self-test](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/48487587319) used synthetic wheels: it reported one missing required file without failing the job, and the same pair passed without the required-file rule. This was not an external maintainer trial.

To cover multiple platform variants, run once per pair. For multiple required paths or custom Python targets, use the Action step above in your own workflow.

## Read the result

| Action output | What it means in report-only mode |
|---|---|
| `0` | The wheel pair passed the selected policy. |
| `1` | The summary contains findings that would block enforcement, but the trial step succeeds. |
| `2` | The input is invalid. The trial step fails. Fix the paths or wheel pair and rerun. |
| No output | The comparison did not complete. Check the setup logs before interpreting the result. |

Don't use `continue-on-error` on this step: it would hide setup and input failures too. Check the job summary even when the job is green. Fix unexpected changes; document deliberate ones with exact, expiring `waivers` if appropriate. When your team is ready to enforce the policy, remove `report-only` or set it to `"false"`. Use `strict: "true"` only if you also want warnings to block releases.

WheelWitness installs its own tooling, not either wheel being compared. It complements, rather than replaces, installed-wheel smoke tests. The summary can include installed paths and package metadata; don't publish a private-wheel report unless authorized.

## First trial for Hassette

Use the published pure-Python Hassette wheel as the baseline and the matching wheel from the next candidate build. Run the snippet in a separate manual job alongside, not instead of, Hassette's [installed-wheel smoke test](https://github.com/NodeJSmith/hassette/pull/3135). Set `python-targets: "3.11 3.12 3.13 3.14"` if those are still the supported versions for that release.

To check the setup before a candidate exists, use the two checksum-pinned public wheels from the [historical Hassette replay](hassette-replay.md). Expect no default-policy blockers for that historical pair and a review warning for the documented rename. The historical replay was run by WheelWitness, not by Hassette; it is not evidence of adoption.

## Standalone ThreeWToolkit pilot workflow

The [complete manual workflow](threewtoolkit-pilot-workflow.yml) accepts a build run ID and artifact name from the same repository. Copy it into that repository's `.github/workflows/` only if you maintain that repo and want to try it. The workflow must be on the default branch to appear under **Actions → ThreeWToolkit wheel pilot → Run workflow**.

Use a trusted build that already uploaded exactly one original `threewtoolkit-*-py3-none-any.whl` at the artifact root. The workflow fetches the released 3.3.0 baseline with a pinned checksum; it does not build, install, or execute ThreeWToolkit. It writes findings to the job summary without blocking release. Invalid inputs still fail. Keep installed-wheel rendering tests separate.

## Trial for required report files (ThreeWToolkit)

This example uses the same tested pin as the quick start above. Add each required installed path on its own line, with exact casing. The check can catch a file that was missing from both releases.

```yaml
- name: Check required report files
  id: required-files
  uses: miriyaladhanwinn/wheelwitness@49ad53f334c199c0bfd3f1c19dfa6ffe7272e3a3
  with:
    baseline: dist/threewtoolkit-3.3.0-py3-none-any.whl
    candidate: ${{ steps.build.outputs.wheel }}
    required-paths: |
      ThreeWToolkit/reports/html/report_template.html
      ThreeWToolkit/reports/latex/beamerthemepetro.sty
    report-only: "true"
```

This is an Action step, not a complete workflow. Fetch and verify the baseline first, and pass the built candidate’s real filename (replace the example `steps.build.outputs.wheel` expression if your build step does not provide it). Both wheels should have the same package name and compatible tags. Keep the installed-wheel report rendering test alongside this file presence check.

To reproduce the known failure without waiting for a new release, use the [checksum-verified historical pair](threewtoolkit-replay.md) (3.2.1 as baseline and 3.3.0 as candidate). Expect two `required-path-missing` findings and policy exit code 1, but a successful report-only step. For the repaired candidate, look for zero `required-path-missing` findings; other comparison rules can still report separate findings.

## Share the outcome

A link to your trial run, release note, or [feedback issue](https://github.com/miriyaladhanwinn/wheelwitness/issues/new) is enough. Tell us whether you found a useful warning, hit a setup problem, or would keep the check for a second release. Please don't attach private wheels.
