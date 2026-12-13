# Try two public PyPI releases

Compare a package you maintain without editing a build pipeline. You can use a fork or a local checkout. The optional helper contacts PyPI to stage the files. The comparison runs offline and never installs the wheels being inspected.

For unpublished or sensitive builds, use the [local CLI](../README.md#quick-start) on files you already have. A public Actions run exposes the project, versions, policy and report to everyone.

## Run in a fork

1. [Fork WheelWitness](https://github.com/miriyaladhanwinn/wheelwitness/fork) if you want an editable copy with its own Actions history. A fork is optional. The [browser](https://miriyaladhanwinn.github.io/wheelwitness/#local) accepts local wheel files directly.
2. In **your fork**, open **Actions** and enable workflows if prompted. Select **Try two public PyPI releases** and then **Run workflow** on `main`. The [workflow source](../.github/workflows/trial.yml) uses read-only repository permissions and requires no user-supplied token.
3. Start with the defaults, or use one of the cases below. For your own package, enter its public project name and two different, explicit versions. Leave optional fields blank unless your policy needs them.
4. Open the completed run’s **Summary**. A green workflow can contain a **FAIL** decision in report-only mode. Invalid input still fails the job. The `public-wheel-inputs` artifact contains `manifest.json` for seven days, without the wheels.

| Project | Previous | Candidate | Optional fields | Expected result on the checked artifacts |
|---|---|---|---|---|
| `packaging` | `25.0` | `26.0` | Leave blank | Pass, no monitored changes |
| `mlx` | `0.31.2` | `0.32.0` | Set `tag` to `cp312-cp312-macosx_15_0_arm64` | Eight missing type stubs |
| `mlx` | `0.31.2` | `0.32.1` | Use the same tag | Pass, all eight restored |
| `ThreeWToolkit` | `3.3.0` | `3.4.0` | Set `required_path` to `ThreeWToolkit/reports/html/report_template.html` | The required template is absent from the candidate |

A **tag filter** selects wheels that advertise one exact expanded tag on both sides. It can reduce download size. A **required tag** checks the candidate’s coverage. To diagnose a missing build, leave the filter empty and set `required_tag`. Filtering out every wheel on one side gives an input error. A compressed wheel retains all its advertised tags, even when selected by just one.

See example runs for [packaging](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132048870), [MLX with missing stubs](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132052378) and [the restored wheel](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132055822). All three workflows finished successfully. Their underlying policy exit codes were 0, 1 and 0.

## Run locally

Use a checkout and Python 3.10+ in a virtual environment.

```sh
python -m pip install .
python demo/pypi_trial.py packaging 25.0 26.0 trial
wheelwitness --matrix trial/previous trial/candidate
```

Run the second command below separately. The intentional regression exits 1.

```sh
python demo/pypi_trial.py mlx 0.31.2 0.32.0 mlx-trial --tag cp312-cp312-macosx_15_0_arm64
wheelwitness --matrix mlx-trial/previous mlx-trial/candidate --python 3.12 --quiet
```

Use a new output directory for each trial. Keep the directory and rerun just `wheelwitness` to compare offline. Review the [matrix guide](../docs/matrix.md) before enforcing a check.

## What was compared

- The helper requests [version-specific public PyPI metadata](https://docs.pypi.org/api/json/#get-a-release), skips source archives and yanked wheels, and checks the selected wheel filenames, names, versions, byte counts and SHA-256 values. The manifest records the sources, selected files, hashes, filter and skipped counts.
- The limit is 128 wheels and 256 MiB across both releases. If a selected download is unavailable, corrupt or over the limit, the helper stops. It does not compare a partial download. For very large matrices, stage files from your own build.
- PyPI metadata can change. The hashes verify agreement with the index at the time of the trial. They cannot establish authorship, safety or runtime compatibility. The [pinned replays](README.md) use a separate reviewed list of specific files for historical comparisons.
- The public examples are our own checks. No participation by the named projects is implied.

## Move from a trial to a release check

Pick one artifact a downstream user needs. Try a required tag or path on a previous release, then test the same rule against your next build using the [report-only Action](../README.md#github-actions). Keep installation and smoke tests. If a result affects your release decision or produces noise, [share the rule and outcome](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md). A short example of a false alarm is useful too.
