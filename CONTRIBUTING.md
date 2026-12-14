# Contributing to WheelWitness

Read the [Code of Conduct](CODE_OF_CONDUCT.md). Keep examples public or synthetic and check for [existing work](https://github.com/miriyaladhanwinn/wheelwitness/issues) before starting.

## First contributions

1. Pick a [starter issue](https://github.com/miriyaladhanwinn/wheelwitness/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), reproduce a confusing diagnostic or try the [browser comparison](https://miriyaladhanwinn.github.io/wheelwitness/). You can report a missing case without writing code.
2. For a change, [fork the repository](https://github.com/miriyaladhanwinn/wheelwitness/fork), clone your copy and create a topic branch. Run the tests below before making edits.
3. Add the smallest example that would catch the problem. For a documentation fix, run the example and note its exit status. For a rule, include a test that should still pass.
4. Push the branch to your fork and open a pull request against `main`. Explain the expected output and paste a short, sanitized before-and-after result.

| To change | Start in | Check with |
|---|---|---|
| Wheel reading and rule behavior | [reader.py](src/wheelwitness/reader.py), [compare.py](src/wheelwitness/compare.py) | [Pair tests](tests/test_wheelwitness.py) |
| Coverage across platforms | [matrix.py](src/wheelwitness/matrix.py) | [Matrix tests](tests/test_matrix.py) |
| Shared project policy | [config.py](src/wheelwitness/config.py), [cli.py](src/wheelwitness/cli.py) | [Configuration tests](tests/test_config.py), [Action tests](tests/test_action.py) |
| Action summaries and exit codes | [run_action.py](ci/run_action.py) | [Action tests](tests/test_action.py) |
| Public package trials | [pypi_trial.py](demo/pypi_trial.py) | [Offline helper tests](tests/test_pypi_trial.py) |
| Browser reports | [Browser sources](web/public) | [Rebuild and test](web/README.md) |

## Run the offline suite

Use a virtual environment and Python 3.10 or newer. From the repository root run the following.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The tests use synthetic inputs and require no package index after installation. Run `python demo/make_matrix.py matrix-demo` and compare the [missing and repaired builds](README.md#quick-start) to see a failure and a pass.

Run `python ci/check_links.py` from a Git checkout to check repository links and section anchors. The [maintenance guide](docs/maintenance.md) describes how to review findings, reproduce releases and verify artifacts.

## Send a useful change

- For a rule, describe the packaging field, the consumer impact, and why the finding should fail or warn. Test both an accidental regression and an intentional or unchanged case.
- Use `demo.make_wheels.make_wheel` to generate minimal fixtures. Include the exact finding rule, subject and exit code. For matrix changes cover both a shared and an unmatched platform.
- For a report bug, use synthetic paths, dependencies and URLs. Never install or import compared artifacts, silently contact an index from a unit test, or include private package data.
- For a public replay, link the upstream report, select the relevant wheel variants and a control, and record the PyPI file URLs, byte counts and SHA-256 values in `demo/wheels.lock.json`. Check the specific affected paths or tags in `demo/replay.py`. A failing exit code alone can have an unrelated cause. Run the [online and offline checks](demo/README.md).
- Update user-facing docs and the changelog. In a pull request describe what you ran and what it showed.

## Report a real release check

Use the [trial form](https://github.com/miriyaladhanwinn/wheelwitness/issues/new?template=release_trial.md) for a public example, useful signal, false alarm or setup difficulty. A public run URL is optional. Share only information you have permission to disclose. Use the [security policy](SECURITY.md) to report suspected security defects privately.

## Troubleshooting exit code 2

| Message | What to check |
|---|---|
| Different distribution | Preserve original filenames. Make sure both wheels belong to the same normalized distribution. |
| Tags do not overlap | In pair mode choose matching Python, ABI and platform variants. For a release-wide tag change, use `--matrix`. |
| No `.whl` files | Place original wheel files at the directory root. Nested builds are outside the search. |
| One distribution and version | Separate old and new wheels. Remove unrelated packages from the staged set. |
| Ambiguous tag | More than one build advertises the same tag. Select the intended build for this comparison. |
| Invalid required tag or path | Use one expanded tag per flag and case-sensitive installed paths with forward slashes. |
| Cannot write report | Choose a new path in an existing, writable directory. Existing reports are protected from overwrites. |
