# Contributing to WheelWitness

## Run the offline suite

Use a virtual environment and Python 3.10 or newer. From the repository root run the following.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The tests use synthetic inputs and require no package index after installation. Run `python demo/make_matrix.py matrix-demo` and compare the [missing and repaired builds](README.md#quick-start) to see a failure and a pass.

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
