# ThreeWToolkit: when two releases are missing the same files

A JOSS reviewer reported that the published 3.3.0 wheel could not render its HTML and LaTeX reports correctly. See the [upstream issue](https://github.com/petrobras/3W/issues/268). This replay verifies the archived filenames, not the reported runtime behavior or adoption of WheelWitness.

After verifying the official PyPI checksums, we inspected the original [3.2.1](https://pypi.org/project/ThreeWToolkit/3.2.1/#files) and [3.3.0](https://pypi.org/project/ThreeWToolkit/3.3.0/#files) wheels without installing or running them. Both omit `ThreeWToolkit/reports/html/report_template.html` and `ThreeWToolkit/reports/latex/beamerthemepetro.sty`. The ordinary comparison reports dependency warnings and passes its default policy. An explicit required-path policy reports both omitted files and exits 1.

### One-command replay

From this checkout, install **WheelWitness only** with `python -m pip install .`, then run:

```sh
python demo/replay_threewtoolkit.py
```

The script fetches the two pinned public artifacts to a temporary directory, validates their SHA-256 hashes, and checks that both expected files are reported. It exits 0 when the replay matches the documented result. Add `--wheel-dir /path/to/wheels` for an offline run with original wheel files.

### Manual replay

Download the two matching `py3-none-any` wheels, keep their filenames, and verify SHA-256 against:

```text
adf269ef8090889836fcf20ba8c9d33b112250c1afb4a422e799b5c76ff163cd  threewtoolkit-3.2.1-py3-none-any.whl
5533ef1f3c82becf4529c15fecc71a72a5357755404348a9285ce49f30aff9e1  threewtoolkit-3.3.0-py3-none-any.whl
```

```sh
wheelwitness threewtoolkit-3.2.1-py3-none-any.whl threewtoolkit-3.3.0-py3-none-any.whl \
  --require-path ThreeWToolkit/reports/html/report_template.html \
  --require-path ThreeWToolkit/reports/latex/beamerthemepetro.sty
```

For a candidate built after the packaging fix, keep the same required paths. Use the Action’s report-only mode for a first trial, then keep an installed-wheel rendering test alongside the archive check. Presence alone cannot verify the templates are correct or render successfully.

### Published follow-up: 3.4.0

The [3.4.0 wheel](https://pypi.org/project/ThreeWToolkit/3.4.0/#files) still omits the same two files. Comparing the verified 3.3.0 and 3.4.0 archives with WheelWitness, the default policy exited `0`; requiring both paths exited `1` and reported both omissions. This release was not announced as a fix for #268. We did not install either wheel or test rendering. The one-command replay above remains pinned to 3.2.1 and 3.3.0.

```text
b578f310af7ae07c508d80c9941ea8b2e70fafa4aba2927f8ed2a9676ea0e7de  threewtoolkit-3.4.0-py3-none-any.whl
```
