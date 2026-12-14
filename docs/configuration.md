# Share a wheel release policy in pyproject.toml

Available in WheelWitness 0.1.5 and later. A maintainer can review the release requirements in the same pull request as a packaging change. Local checks and GitHub Actions can read the same file.

## Start from a browser check

1. [Open a typing marker check](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=packaging&before=25.0&after=26.0&path=packaging%2Fpy.typed). Preview the releases and check the wheel contents.
2. Open **Check your next build with GitHub Actions** and select **Keep these checks in pyproject.toml**. This option appears when you set a requirement, Python target or strict mode. You can also use it after a [local comparison](https://miriyaladhanwinn.github.io/wheelwitness/#local).
3. Copy the policy into your project. If you already use `[tool.wheelwitness]`, merge the settings into the existing table. Review every required path and tag before committing. The browser exports only the checks you chose. It never infers project requirements from a wheel.
4. Copy the matching Action step after checkout and build. The step keeps the public baseline version or local filenames separate from the reusable policy. Update those inputs for your next release.

## Try it on two small wheels

In an empty directory, use a virtual environment with Python 3.10 or later. Download two universal wheels. The packages being compared are never installed by WheelWitness.

```sh
python -m pip install wheelwitness==0.1.5
python -m pip download --no-deps --only-binary=:all: packaging==25.0 -d previous
python -m pip download --no-deps --only-binary=:all: packaging==26.0 -d candidate
```

Put this table in `pyproject.toml`. If you already have a `[tool.wheelwitness]` table, edit it in place.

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

Expect a pass. Now add a file that the wheel does not ship. Run this command separately because the expected exit code is 1.

```sh
wheelwitness --matrix previous candidate --config pyproject.toml --require-path packaging/missing.txt --quiet
```

The result should include `required-path-missing` for `py3-none-any::packaging/missing.txt`. The original file and tag are still required. See the [typing marker walkthrough](https://miriyaladhanwinn.github.io/wheelwitness/py-typed.html) for a check that needs only Python's standard library.

## Available settings

| Setting | Meaning | How flags and Action inputs combine |
|---|---|---|
| `required-paths` | Exact, case-sensitive installed file paths. Use forward slashes. Every candidate wheel must contain each file. | Add `--require-path` or `required-paths`. |
| `required-tags` | Exact expanded interpreter, ABI and platform tags. Each must occur somewhere in the candidate release. Requires matrix mode. | Add `--require-tag` or `required-tags`. |
| `python-targets` | Stable Python versions as quoted strings. Each target samples a change in `Requires-Python`. | Add `--python` or `python-targets`. If neither source specifies targets, the checker samples 3.8.0 through 3.15.0. |
| `strict` | A TOML boolean. When true, unwaived warnings block the check too. Defaults to false. | `--strict` or the Action's `strict: "true"` enables this even when the file says false. An omitted or false Action input preserves strict mode set by the file. |

All settings are optional. Choose at least one. List settings take a TOML array of 1 to 1,024 non-empty strings without surrounding whitespace. Repeat values are checked once. Omit a setting when you have no values to require. For a single pair of wheels, omit `required-tags` and `--matrix`.

The file must be UTF-8 TOML up to 1 MiB. Use a path relative to the working directory or an absolute path. WheelWitness reads only the file you explicitly select and only uses the `[tool.wheelwitness]` table. Other project tables are ignored. There is no automatic search in the current directory, a parent directory or the wheels. A missing file or table, malformed TOML, unsupported key or invalid value produces exit 2.

## Run the same policy in GitHub Actions

In a job with read-only repository permissions, check out the reviewed policy and build your wheels into a clean `dist/` directory. Put this step after the build. Replace `packaging==25.0` with your public distribution and its actual previous release, then adjust the TOML requirements to match your project.

```yaml
- name: Check the wheel release policy
  id: wheels
  uses: miriyaladhanwinn/wheelwitness@68ca2ff9211f536dc1891ea559a1c7f4e6e9b1c9
  with:
    pypi-baseline: "packaging==25.0"
    candidate: dist
    config: pyproject.toml
    report-only: "true"
```

`pypi-baseline` enables matrix mode. To use your own staged files, replace that input with `baseline: previous` and `matrix: "true"` on separate lines. The Action reads the configured file from the runner workspace before fetching any public baseline. The file is never sent to PyPI. See the [download limits and tag filter](matrix.md#action-inputs).

Report-only mode preserves the policy result in `steps.wheels.outputs.exit-code` while allowing the job to continue after a policy failure. Invalid input, including invalid configuration, still stops the step. Remove `report-only` to enforce the result.

## Review the result

- The text and Markdown reports identify project policy mode and show the required paths and strict setting. Matrix reports list the required tags.
- With `--format json`, configured checks add `policy.required_paths` and `policy.strict`. The effective Python versions remain in `python_targets` and matrix tags in `matrix.required_tags`. Paths can be sensitive. Review reports before sharing.
- Keep [waivers](matrix.md#json-and-exact-waivers), output destinations, report-only mode, baseline sources and release dates outside TOML. They stay explicit in the invocation. When evaluating proposed changes, use the policy from a trusted revision or review the policy diff before relying on the result.

[WheelWitness's own project table](../pyproject.toml) requires its universal wheel and three Python modules. The [release job](../.github/workflows/check.yml) runs that policy on the previous release and a new wheel built from the source distribution.
