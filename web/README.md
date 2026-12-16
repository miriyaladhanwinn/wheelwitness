# Browser comparison

Both live checks start on demand. The [worker loader](public/runtime-loader.mjs) requests Python and the fixed checker archives in parallel from this site (about 13 MiB before HTTP compression). The timer shows elapsed time for the current step. Cancelling stops the worker and keeps the current inputs for another attempt. The [browser test](smoke.mjs) pauses one archive in each workflow to test cancellation and retry at mobile width.

[Explore an example](https://miriyaladhanwinn.github.io/wheelwitness/#mlx) or [compare local wheels](https://miriyaladhanwinn.github.io/wheelwitness/#local). The first view renders seven saved reports across four projects without downloading Python. The local tab runs the released Python CLI in a Web Worker, even for the synthetic sample. It also builds a report-only Action step from the selected filenames and policy.

When a user specifies checks, the Actions panel also offers a [shared project policy](../docs/configuration.md#start-from-a-browser-check). Both pages use [the same exporter](public/action.mjs). Only explicit requirements, Python targets and strict mode belong in the TOML table. Changing a file or an input clears both snippets. The [runtime test](test.mjs) reads the exported table with the released CLI and compares its findings with the equivalent flags.

## Public PyPI trial

**Preview latest two** uses the [PyPI Index API](https://docs.pypi.org/api/index-api/) only on request. The [Python bridge](pypi_bridge.py) selects two exact versions from wheel filenames. It ignores index download URLs and passes the pair to the same version-specific preview as **Preview tags**. Keep the [selection rules](../demo/pypi-trial.md#how-the-latest-pair-is-chosen) and [offline index examples](trial-test.mjs) in sync.

For [multiple requirements](../demo/pypi-trial.md#check-several-model-files-together), the URL repeats the `path` and `requireTag` keys. Each value is a single line. The browser validates the full list before fetching release metadata. An exported workflow uses newline-delimited strings in the existing `required_path` and `required_tag` fields. A single requirement still uses the original link and workflow formats.

The optional [Python samples](../demo/pypi-trial.md#review-an-intentional-python-support-change) use a single space-separated `python` field in the link and `python_targets` in the workflow. The released CLI parser expands `3.11` to `3.11.0`. Blank inputs leave the choice of samples to the CLI and omit the field from both exports.

The [workflow inputs](../demo/pypi-trial.md#repeat-a-browser-check) download uses the same validated project, versions, filter and explicit requirements as the share link. It excludes the manifest, URLs and findings. No button starts a remote run. The CLI example reads JSON on standard input so a package name or path never becomes shell code.

The [missing template trial](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html#project=threewtoolkit&before=3.3.0&after=3.4.0&path=ThreeWToolkit%2Freports%2Fhtml%2Freport_template.html) sets an explicit required file. The optional `path` and `requireTag` fragment fields are checked before any requests to PyPI. Requirements stay out of the file manifest and the network requests. The browser sends the validated requirements to the released CLI during inspection. The pinned Action step compares the selected public candidate to the next build in `dist/`. A filter restricts only the public baseline in the Action. Generated steps use project, version and explicit user inputs, with no values from inside the archives.

The [public release page](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html) is separate from local file selection. Opening a link only populates public inputs. A preview fetches version-specific metadata from PyPI. Only a second click downloads wheels from files.pythonhosted.org. Requests omit credentials and referrers and reject redirects. Tag-only results come from filenames. The full check verifies every selected file against PyPI before running the released matrix checker.

The build bundles [the shared file selector](../demo/pypi_manifest.py) and [its browser interface](pypi_bridge.py) in a separate archive. Only the public worker loads it. Keep public PyPI requests out of the local page and worker. The two paths deliberately share the checker and comparison limits. Use the [trial guide](../demo/pypi-trial.md) to check a real package.

## Rebuild the site

The [typing marker guide](https://miriyaladhanwinn.github.io/wheelwitness/py-typed.html) uses only published wheels. The [replay workflow](../.github/workflows/replay.yml) checks that the installed path passes and the source path fails for the documented reason. If you add another guide, include its canonical URL in [the sitemap](public/sitemap.xml) and exercise the public link at mobile width in [the browser test](smoke.mjs).

From the repository root with Python 3.14, use a new output directory.

```sh
python web/build.py _site
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Open [the local server](http://127.0.0.1:8000/). The build downloads pinned archives and licenses from PyPI, GitHub and npm. Use `--cache DIRECTORY` for offline builds with files named as in [build.py](build.py). Each digest is checked before use. No package manager is needed in a visitor’s browser.

Only `_site/` is published. The site serves its own runtime and has no upload endpoint. It reads wheel files into a temporary filesystem outside Python’s import path and terminates its worker after each run. The page renders findings as text. Do not add user data to URLs, analytics, error reports or persistent storage. The [privacy page](public/about.html) explains browser limits, hosting logs and licenses.

## Verify changes

Use Node 24 and the same release and dependency as the browser in a fresh virtual environment. The following commands assume a POSIX shell.

```sh
cp _site/runtime/wheelwitness.zip wheelwitness-0.1.5-py3-none-any.whl
cp _site/runtime/packaging.zip packaging-26.4-py3-none-any.whl
python -m pip install --no-index ./wheelwitness-0.1.5-py3-none-any.whl ./packaging-26.4-py3-none-any.whl
python demo/make_matrix.py matrix-demo
node web/test.mjs _site matrix-demo python
```

With the server running, use a second terminal for the optional Chrome test. It needs an installed Google Chrome. The npm dependency is only for this test.

```sh
npm ci --prefix web --ignore-scripts --no-audit --no-fund
node web/smoke.mjs http://127.0.0.1:8000/ matrix-demo
```

The [Pages workflow](../.github/workflows/pages.yml) checks the engine against CPython, then exercises the UI in Chrome. PyPI requests use synthetic responses in both suites. The tests check for requests before consent, invalid hashes, oversized downloads, tag filtering and stale results. Pass `_site` as a third argument to `web/smoke.mjs` to generate the four social preview screenshots from public examples as CI does. Only the main branch in the upstream repository can publish. Pull requests and forks can test changes without deploying them.

## Refresh case studies

Use the [public replay cache](../demo/README.md#run-from-the-checkout) with all six projects. These commands fetch about 78 MiB. The second command checks every selected file and invokes the pinned CLI from an isolated Python process.

```sh
python demo/replay.py --download-to ../wheels
python web/examples.py ../wheels --check
```

Omit `--check` to regenerate [examples.json](public/examples.json) deliberately. Review the changes alongside the case descriptions and tests. For an engine update, verify the public release and attestations first, update the pinned assets, version labels, workflow filenames and Action revision, then repeat all checks.
