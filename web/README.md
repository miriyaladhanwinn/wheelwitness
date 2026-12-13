# Browser comparison

[Explore an example](https://miriyaladhanwinn.github.io/wheelwitness/#mlx) or [compare local wheels](https://miriyaladhanwinn.github.io/wheelwitness/#local). The first view renders seven saved reports across four projects without downloading Python. The local tab runs the released Python CLI in a Web Worker, even for the synthetic sample. It also builds a report-only Action step from the selected filenames and policy.

## Public PyPI trial

The [public release page](https://miriyaladhanwinn.github.io/wheelwitness/pypi.html) is separate from local file selection. Opening a link only populates public inputs. A preview fetches version-specific metadata from PyPI. Only a second click downloads wheels from files.pythonhosted.org. Requests omit credentials and referrers and reject redirects. Tag-only results come from filenames. The full check verifies every selected file against PyPI before running the released matrix checker.

The build bundles [the shared file selector](../demo/pypi_manifest.py) and [its browser interface](pypi_bridge.py) in a separate archive. Only the public worker loads it. Keep public PyPI requests out of the local page and worker. The two paths deliberately share the checker and comparison limits. Use the [trial guide](../demo/pypi-trial.md) to check a real package.

## Rebuild the site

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
cp _site/runtime/wheelwitness.zip wheelwitness-0.1.4-py3-none-any.whl
cp _site/runtime/packaging.zip packaging-26.4-py3-none-any.whl
python -m pip install --no-index ./wheelwitness-0.1.4-py3-none-any.whl ./packaging-26.4-py3-none-any.whl
python demo/make_matrix.py matrix-demo
node web/test.mjs _site matrix-demo python
```

With the server running, use a second terminal for the optional Chrome test. It needs an installed Google Chrome. The npm dependency is only for this test.

```sh
npm ci --prefix web --ignore-scripts --no-audit --no-fund
node web/smoke.mjs http://127.0.0.1:8000/ matrix-demo
```

The [Pages workflow](../.github/workflows/pages.yml) checks the engine against CPython, then exercises the UI in Chrome. PyPI requests use synthetic responses in both suites. The tests check for requests before consent, invalid hashes, oversized downloads, tag filtering and stale results. Pass `_site` as a third argument to `web/smoke.mjs` to generate the three social preview screenshots from public examples as CI does. Only the main branch in the upstream repository can publish. Pull requests and forks can test changes without deploying them.

## Refresh case studies

Use the [public replay cache](../demo/README.md#run-from-the-checkout) with all five projects. These commands fetch about 78 MiB. The second command checks every selected file and invokes the pinned CLI from an isolated Python process.

```sh
python demo/replay.py --download-to ../wheels
python web/examples.py ../wheels --check
```

Omit `--check` to regenerate [examples.json](public/examples.json) deliberately. Review the changes alongside the case descriptions and tests. For an engine update, verify the public release and attestations first, update the pinned assets, version labels, workflow filenames and Action revision, then repeat all checks.
