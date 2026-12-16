# Compare a release matrix

Use `--matrix` when your build produces multiple wheel files. Run the check on a machine with Python 3.10+ regardless of the target platforms. It never runs the wheels.

## Stage the two releases

Put each release in a separate, flat directory. Preserve the original filenames and verify the provenance of the baseline. A directory can also contain an sdist or other non-wheel files. Only top-level `.whl` entries participate. If your CI downloads build artifacts into nested directories, collect the wheels into a single directory per release before running the check.

```text
previous/
  demo-1.0-cp312-cp312-manylinux_2_28_aarch64.whl
  demo-1.0-cp312-cp312-win_amd64.whl
candidate/
  demo-1.1-cp312-cp312-win_amd64.whl
```

```sh
wheelwitness --matrix previous candidate --format json --output matrix.json
```

This example exits 1. Windows still has a matching build. Linux ARM64 lost its tag. Recreate the example with `python demo/make_matrix.py matrix-demo` and use `matrix-demo/previous` and `matrix-demo/candidate` as the input directories.

## How matching works

1. Validate every wheel, including newly introduced builds. Each directory must contain one distribution and one version. Versions may differ between directories. Filenames and internal tags must agree.
2. Expand [compressed compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/#compressed-tag-sets). For example, `py2.py3-none-any` contributes `py2-none-any` and `py3-none-any`.
3. Compare the two sets of exact tags. A tag lost from the entire release triggers `wheel-tag-removed`. A missing `--require-tag` triggers `required-tag-missing`, even if it was already absent. A single missing tag produces only one of these findings, with the required check taking priority.
4. Check every `--require-path` once per candidate wheel, even on newly added platforms.
5. Compare each distinct pair sharing one or more tags once. This covers split and merged wheels without duplicating the same content check for each alias. Check the release version once.

If **no tags overlap**, matrix mode reports all lost tags as policy failures. It cannot compare contents across disjoint builds. Single-pair mode treats that input as a pairing error. In either mode, every unwaived failure blocks the gate.

An empty directory, a symlinked wheel, more than 512 wheels or 1,000,000 installed paths per release, or two wheels advertising the same expanded tag gives exit 2. With multiple build numbers for one tag, stage the intended build explicitly. WheelWitness never guesses which build clients will select.

## Require an explicit platform

```sh
wheelwitness --matrix previous candidate \
  --require-tag cp312-cp312-manylinux_2_28_aarch64 \
  --require-tag cp314-cp314-manylinux_2_28_aarch64 \
  --require-path demo/__init__.py
```

Use one exact `interpreter-abi-platform` triple per flag. Tags are normalized to lower case. Dotted lists and wildcards are invalid in the requirement. The example requires the standard CPython 3.14 ABI. A `cp314-cp314t-…` free-threaded build provides a different ABI. See the [Autobahn replay](../demo/autobahn-replay.md).

Exact tag coverage is a release policy. A changed manylinux floor, a switch to `abi3`, or a move to a universal wheel can change the named tags without breaking every previously supported environment. Review the actual tags and test installs. The checker does not emulate pip's compatibility ordering, infer binary compatibility or resolve dependencies.

## Action inputs

Use `config: pyproject.toml` to share a [project policy](configuration.md) with local CLI users. The Action requires an explicit path to the checked-out policy. You can still pass extra requirements directly.

Choose one baseline source. The candidate stays on the runner in both modes.

| Input | Baseline | Candidate |
|---|---|---|
| `pypi-baseline: "packaging==25.0"` | Exact public release, automatically enables matrix mode | Directory of freshly built wheels |
| `baseline: previous` and `matrix: "true"` | Directory of previously verified wheels | Directory of freshly built wheels |
| `baseline: previous/pkg-1.0-py3-none-any.whl` | Local wheel in pair mode | Single wheel path |

The Action installs WheelWitness. Only the first mode requests a public baseline from pypi.org and files.pythonhosted.org. It skips source archives and yanked files. It checks each wheel against its advertised filename, size and SHA-256 before comparing. A missing release, failed download, ambiguous build, empty selection or invalid digest stops the job even in report-only mode. The public baseline limit is 128 wheels and 256 MiB. For an immutable replay, keep verified local wheels and their hashes. Index listings can change.

For a partial public baseline, add `pypi-tag: "cp312-cp312-macosx_15_0_arm64"` or another exact tag advertised by the published wheel. This filter restricts only baseline downloads. Every local candidate still needs to satisfy `required-paths`. Omitting a baseline platform also omits its automatic loss check. Use `required-tags` for any platform you always promise, or leave the filter empty for a full comparison.

This example uses staged directories.

```yaml
- name: Inspect the release matrix
  id: wheels
  uses: miriyaladhanwinn/wheelwitness@68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9
  with:
    matrix: "true"
    baseline: previous
    candidate: candidate
    required-tags: |
      cp312-cp312-manylinux_2_28_aarch64
      cp314-cp314-manylinux_2_28_aarch64
    required-paths: |
      demo/__init__.py
    report-only: "true"
```

Optional `python-targets` takes space-separated versions. `required-tags` and `required-paths` use one value per line. Set `strict: "true"` to block on warnings. Supply a JSON file with `waivers: policy.json`. Add `as-of: "2027-01-01"` only to replay a historical policy decision. A live gate should evaluate expiry against the current UTC date.

The summary shows the number of wheels, compared pairs, tag changes and findings. A large summary is truncated at a complete line to fit GitHub's [step summary size limit](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#step-isolation-and-limits). Use the CLI's `--output` option to retain the full report. Report-only mode keeps the original `exit-code` output (0, 1 or 2) and only converts a policy failure into a successful step.

### Save the full Action report

The [current Action definition](../action.yml) supports `save-report: "true"`. The earlier 0.1.5 revision in the example above supports the summary only. To save the report, pin this [tested revision](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49826205046) or a later revision containing that input.

```yaml
- name: Check staged wheels
  id: wheels
  uses: miriyaladhanwinn/wheelwitness@794957a08b5c8afffe298ed958e82c4790ab2ce0
  with:
    matrix: "true"
    baseline: previous
    candidate: candidate
    report-only: "true"
    save-report: "true"
- name: Read the decision
  shell: python
  env:
    REPORT_PATH: ${{ steps.wheels.outputs.report-path }}
  run: |
    import json, os
    from pathlib import Path
    report = json.loads(Path(os.environ["REPORT_PATH"]).read_text(encoding="utf-8"))
    print(report["gate"], len(report["findings"]))
```

The `report-path` output points to a new JSON file in the runner's temporary directory. The file and the Markdown summary come from the same comparison. The file keeps all findings even if the summary is shortened. A policy failure still produces a report. Invalid inputs and failed writes return exit 2 and leave the output unset.

An enforced policy failure stops normal step execution. To process failures, add `if: ${{ !cancelled() && steps.wheels.outputs.report-path != '' }}` to the reading step. The Action never uploads the file. Review paths, waiver reasons and other details before saving an artifact. The [fork trial](../.github/workflows/trial.yml) uploads only records from public wheels.

## JSON and exact waivers

The original pair-mode schema stays at version 1. Matrix mode adds a `matrix` object with `baseline_wheels`, `candidate_wheels`, `added_tags`, `removed_tags`, `required_tags` and `pairs`. A pair lists the two filenames and sorted shared tags. The example above would have one pair. A candidate absent from every pair has no corresponding baseline for content comparison.

Use the exact `rule` and `subject` in the report. A waiver for one platform must not hide a different platform's failure.

| Finding | Example subject |
|---|---|
| Removed or missing tag | `cp312-cp312-win_amd64` |
| Content changed in a matched pair | `cp312-cp312-win_amd64::console_scripts:demo` |
| Required file missing in a candidate | `py2-none-any,py3-none-any::demo/report.html` |
| Version warning | `demo` |

For pair-specific changes, the prefix contains every sorted, shared tag. For a required file, the prefix contains every tag of that candidate. Changing the tag set therefore calls for a fresh waiver review.

```json
{
  "waivers": [
    {
      "rule": "wheel-tag-removed",
      "subject": "cp312-cp312-win_amd64",
      "reason": "Windows build retired in the published support policy",
      "expires": "2027-06-30"
    }
  ]
}
```
