# Try two public PyPI releases

Compare a package you maintain without editing a build pipeline. Use the public browser trial, a fork or a local checkout. All three contact PyPI for public metadata and compare selected files on the device or runner without installing them.

For unpublished or sensitive builds, use the [local CLI](../README.md#quick-start) on files you already have. A public Actions run exposes the project, versions, policy and report to everyone.

## Try it in a browser

1. Open the [public trial](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html). Enter your public package name or start with [MLX on macOS ARM64](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=mlx&before=0.31.2&after=0.32.0&tag=cp312-cp312-macosx_15_0_arm64). Opening a link only fills in the form.
2. Select **Preview latest two** to look up a pair, or enter two versions and select **Preview tags** to use those exact releases. Both buttons load Python in your browser and read public metadata from PyPI. Review the version fields, tag changes and download size. **Save manifest** records the selected file URLs, byte counts and hashes. **Copy trial link** shares only the inputs. PyPI metadata can change.
3. Choose **Check wheel contents** to download the selected wheels from files.pythonhosted.org. The browser verifies every file against the manifest and runs the matrix checks, including any requirements you supplied. Download the JSON report or change the versions and repeat. The MLX example should show eight missing stubs. Try **MLX repaired** to check the next version.
4. Open **Check your next build with GitHub Actions** to copy a report-only step. It uses the selected candidate as the public baseline for your next build and keeps your explicit requirements. Put only that new release's wheels in `dist/` and run the step after your build. Change the pinned version after publishing. A shared tag filter restricts both releases in the browser and only the public download in the Action.

The browser accepts 128 wheels and 128 MiB combined for file inspection. A large release can still be useful for a tag preview. Try a shared tag to compare fewer files. The [saved Autobahn report](https://miriyaladhanwinn.github.io/wheelwitness/#autobahn-abi) focuses on Linux ARM64. The unfiltered PyPI trial includes other platforms as well.

### How the latest pair is chosen

**Preview latest two** makes one extra request to the [PyPI Index API](https://docs.pypi.org/api/index-api/) for the project you entered. WheelWitness orders distinct versions using [Python packaging rules](https://packaging.python.org/en/latest/specifications/version-specifiers/). For example, 1.10 follows 1.9. It picks the two highest stable versions with at least one wheel available. This includes post-releases and skips prereleases, development builds, local versions, yanked files and source-only releases.

The lookup uses all platforms before applying your shared tag filter. If a platform is missing, clear the filter to see the change. You can always enter versions manually, including prereleases. Use **Preview tags** for a remembered pair or when the project index exceeds 4 MiB.

On success, the two version fields show the selected pair. Links, workflow inputs and the generated Action step always use exact versions. Opening a shared link next month will still select the original pair. To see newer releases, select **Preview latest two** again.

### Review an intentional Python support change

The [packaging changelog](https://packaging.pypa.io/en/stable/changelog.html) records the end of Python 3.9 support in 26.4. Choose **Preview tags** and then **Check wheel contents** for each of these links. Both compare the same two wheels.

1. [Check 26.3 against 26.4 with the default samples](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=packaging&before=26.3&after=26.4). The wheel tag stays `py3-none-any`, but `Requires-Python` changes from `>=3.9` to `>=3.10`. The check fails because the candidate drops the 3.9.0 sample.
2. [Check only 3.10 and 3.11](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=packaging&before=26.3&after=26.4&python=3.10.0+3.11.0). The gate passes for these two samples. The `python-spec-changed` warning still shows the change.

Choose samples based on the versions you promise to support. In **Check specific Python versions**, enter up to 16 versions separated by spaces. `3.11` means `3.11.0`. You can also enter patch versions. Leave the field blank for the default samples from 3.8.0 through 3.15.0. This check looks for lost support in matching wheels. It cannot prove that a wheel installs or runs on those interpreters.

### Check a file absent in both versions

Open the [missing template example](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=threewtoolkit&before=3.3.0&after=3.4.0&path=ThreeWToolkit%2Freports%2Fhtml%2Freport_template.html). The **Require files or platforms** section contains `ThreeWToolkit/reports/html/report_template.html`. Preview the tags and check the contents. The result includes `required-path-missing`. Clear the required file and repeat. The check passes because an ordinary comparison cannot infer that users need a file that neither wheel ships.

Requirements apply during file inspection. To check an expected platform, leave the shared tag filter blank and enter an exact required tag. A shared tag filter can hide other platforms. A copied link contains the project, versions, tag filter and any explicit requirements. See [privacy and limits](https://miriyaladhanwinn.github.io/wheelwitness/about.html) before sharing.

### Check several model files together

An [EyeDentify3D installation report](https://github.com/EveCharbie/EyeDentify3d/issues/45) describes missing model files. Look at the [1.0.7 and 1.0.8 wheels](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=eyedentify3d&before=1.0.7&after=1.0.8&path=eyedentify3d%2Fmodel%2Fhead_model.bioMod&path=eyedentify3d%2Fmodel%2Fjaw_s.vtp&path=eyedentify3d%2Fmodel%2Fskull_s.vtp) and choose **Preview tags**, then **Check wheel contents**. Both versions still provide a `py3-none-any` wheel. Three files disappeared from that wheel.

```text
eyedentify3d/model/head_model.bioMod
eyedentify3d/model/jaw_s.vtp
eyedentify3d/model/skull_s.vtp
```

1. Keep all three paths. Expect three `required-path-missing` blockers. The [WheelWitness trial run](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49853404662) recorded the same result. It stayed green in report-only mode.
2. Clear the file list and run the check again. The same removals now produce `installed-path-removed` warnings. The default gate passes.
3. To reproduce both decisions from a checkout, run `python demo/replay.py --case eyedentify3d --download`. This checks the [pinned wheel files](wheels.lock.json). It does not test the application or conda packages.

For your own release, enter one requirement per line. The browser accepts up to 16 installed paths and 16 exact tags. Paths apply to every selected candidate wheel. A tag can be satisfied by any selected candidate wheel. Leave the shared tag filter empty to check multiple tags. For larger lists, use a [project configuration file](../docs/configuration.md).

## Run in a fork

1. [Fork WheelWitness](https://github.com/miriyaladhanwinn/wheelwitness/fork) if you want an editable copy with its own Actions history. A fork is optional. The [browser](https://miriyaladhanwinn.github.io/wheelwitness/#local) accepts local wheel files directly.
2. In **your fork**, open **Actions** and enable workflows if prompted. Select **Try two public PyPI releases** and then **Run workflow** on `main`. The [workflow source](../.github/workflows/trial.yml) uses read-only repository permissions and requires no user-supplied token.
3. Start with the defaults, or use one of the cases below. For your own package, enter its public project name and two different, explicit versions. Leave optional fields blank unless your policy needs them.
4. Open the completed run’s **Summary**. A green workflow can contain a **FAIL** decision in report-only mode. Invalid input still fails the job. Download the `public-wheel-inputs` artifact within seven days for the [three result files](#repeat-a-browser-check). The workflow never uploads the wheels.

| Project | Previous | Candidate | Optional fields | Expected result on the checked artifacts |
|---|---|---|---|---|
| `packaging` | `25.0` | `26.0` | Leave blank | Pass, no monitored changes |
| `packaging` | `26.3` | `26.4` | Leave blank | Fail, Python 3.9.0 support dropped |
| `packaging` | `26.3` | `26.4` | Set `python_targets` to `3.10.0 3.11.0` | Pass with a Python requirement warning |
| `mlx` | `0.31.2` | `0.32.0` | Set `tag` to `cp312-cp312-macosx_15_0_arm64` | Eight missing type stubs |
| `mlx` | `0.31.2` | `0.32.1` | Use the same tag | Pass, all eight restored |
| `ThreeWToolkit` | `3.3.0` | `3.4.0` | Set `required_path` to `ThreeWToolkit/reports/html/report_template.html` | The required template is absent from the candidate |

A **tag filter** selects wheels that advertise one exact expanded tag on both sides. It can reduce download size. A **required tag** checks the candidate’s coverage. To diagnose a missing build, leave the filter empty and set `required_tag`. Filtering out every wheel on one side gives an input error. A compressed wheel retains all its advertised tags, even when selected by just one.

See example runs for [packaging](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132048870), [MLX with missing stubs](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132052378) and [the restored wheel](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49132055822). All three workflows finished successfully. Their underlying policy exit codes were 0, 1 and 0.

### Repeat a browser check

Use this when you want to keep a comparison with your project's run history. For a one-time inspection you can stay in the browser. With multiple files or tags, use the JSON download and GitHub CLI below so each line reaches the workflow intact.

1. Open the [typing marker check](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=packaging&before=25.0&after=26.0&path=packaging%2Fpy.typed) or enter your own **public** project and two versions. Select **Preview tags**, then **Check wheel contents**.
2. Open **Repeat this comparison in your fork**. Review the fields and choose **Save workflow inputs**. The file contains the project, exact versions and any tag filter, required files, required tags or Python samples you supplied. Keep private information out of all fields. Saving the file sends nothing to GitHub.
3. Follow the [fork setup](#run-in-a-fork) above. Use the current `main` branch. If you already have a fork, check that it includes the current trial workflow. Either enter the saved fields in the GitHub form or use the [GitHub CLI](https://cli.github.com/manual/gh_workflow_run) from the download folder. Replace `OWNER` with your own account. Running the command starts a public workflow in that fork.

In Bash, use

```sh
gh workflow run trial.yml --repo OWNER/wheelwitness --json < wheelwitness-trial.json
```

In PowerShell 7, use

```powershell
Get-Content -Raw -Encoding utf8 ./wheelwitness-trial.json | gh workflow run trial.yml --repo OWNER/wheelwitness --json
```

The **public-wheel-inputs** artifact has three files.

| File | What to check |
|---|---|
| `wheelwitness-trial.json` | The workflow inputs. For a later release, update the two version strings and review your requirements before running it again. |
| `manifest.json` | The selected filenames, sizes and SHA-256 hashes. PyPI can change which files it lists. Compare these with the browser manifest before comparing results. |
| `report.json` | The complete decision, findings and wheel coverage. Read `gate` even when the workflow is green. |

For two project-run examples, see the [passing typing marker check](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49826194240) and [missing template check](https://github.com/miriyaladhanwinn/wheelwitness/actions/runs/49826205046). The second reports `required-path-missing`. Both workflows finished successfully in report-only mode. The inputs, manifests and full reports matched the browser results for both checks.

If a result surprised you, [describe what you expected](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md) and include only public details you want to share.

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
