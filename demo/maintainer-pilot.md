# Try WheelWitness on one release

Start with a read-only, report-only check alongside your normal build and installed-wheel tests. Choose a verified previous wheel and a candidate from a trusted build. Keep both original filenames. For a full set of platform builds, use the [matrix example](../docs/matrix.md#action-inputs).

## Add a step to an existing job

```yaml
- name: Check wheel release changes
  id: wheel-check
  uses: miriyaladhanwinn/wheelwitness@f9cfb3724afe13d0629f255e92d3539c745ee7f4
  with:
    baseline: dist/example-1.0-py3-none-any.whl
    candidate: dist/example-1.1-py3-none-any.whl
    python-targets: "3.10 3.11 3.12"
    report-only: "true"
```

The snippet pins the [revision tested on GitHub](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49091789132). Replace the paths and Python targets with yours. If your users need a template, schema or configuration file, add `required-paths` under `with`.

```yaml
required-paths: |
  example/templates/report.html
  example/schemas/settings.json
```

## Run a separate manual check

The [manual workflow](manual-wheel-pilot.yml) accepts a previously built pair from an Actions run in your own repository. It runs only when manually triggered.

1. In a trusted build job, verify the baseline against the published checksum. Put both wheels into one Actions artifact with the original filenames at its root. The example below uploads only those two files.
2. Copy `demo/manual-wheel-pilot.yml` into `.github/workflows/` on your default branch. Open **Actions → WheelWitness release trial → Run workflow**.
3. Enter the number following `/actions/runs/` in the producer run URL, the artifact name and both filenames. Optionally enter one exact required path. Open the job summary after it finishes.

```yaml
- name: Upload one verified wheel pair
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
  with:
    name: wheel-pair
    path: |
      dist/example-1.0-py3-none-any.whl
      dist/example-1.1-py3-none-any.whl
    if-no-files-found: error
    retention-days: 7
```

The workflow downloads the Actions artifact. It cannot independently establish the source or authenticity of either file. The Action installs WheelWitness and only reads the inputs. Keep private wheel reports private.

## Interpret the result

| `steps.wheel-check.outputs.exit-code` | In report-only mode |
|---|---|
| `0` | Policy passed. Review any warnings in the summary. |
| `1` | The step succeeds and the summary lists what would block enforcement. |
| `2` | The step fails because the inputs are invalid. Fix the pair, directory or policy and retry. |
| Missing | Setup or comparison did not finish. Inspect the logs. |

Avoid `continue-on-error` here because it could hide setup failures. When the signal is useful, remove `report-only` to enforce the policy. Use `strict: "true"` only if all unwaived warnings should block publication.

## Give feedback

A [trial report](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md) can include a public run link, the finding that mattered and whether the result changed a release decision. A false alarm or difficult setup is useful feedback too. Do not attach private wheels, credentials or sensitive metadata.
