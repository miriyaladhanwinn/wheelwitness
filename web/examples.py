"""Regenerate static, public case reports using the released WheelWitness CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from build import verified  # sibling web/build.py

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "web/public/examples.json"
CASES = {
    "mlx": ((("0.31.2", "0.32.0"), ("0.31.2", "0.32.1")), ["--python", "3.12"]),
    "autobahn": (
        (("25.12.2", "26.6.1"), ("25.12.2", "26.7.1"), ("26.6.2", "26.7.1")),
        [
            "--matrix",
            "--require-tag",
            "cp312-cp312-manylinux_2_28_aarch64",
            "--require-tag",
            "cp314-cp314-manylinux_2_28_aarch64",
        ],
    ),
    "threewtoolkit": (
        (("3.3.0", "3.4.0"),),
        [
            "--require-path",
            "ThreeWToolkit/reports/html/report_template.html",
            "--require-path",
            "ThreeWToolkit/reports/latex/beamerthemepetro.sty",
        ],
    ),
    "hassette": ((("0.68.0", "0.69.0"),), []),
}


def reports(source: Path, assets: Path | None) -> dict:
    # Only executable code here is the pinned release and its pinned dependency.
    pins = json.loads((ROOT / "demo/wheels.lock.json").read_text(encoding="utf-8"))
    result = {}
    with TemporaryDirectory() as folder:
        runtime = []
        for name in (
            "wheelwitness-0.1.5-py3-none-any.whl",
            "packaging-26.4-py3-none-any.whl",
        ):
            path = Path(folder) / name
            path.write_bytes(verified(name, assets))
            runtime.append(str(path))
        runner = (
            "import sys; sys.path[:0]=sys.argv[1:3]; from wheelwitness.cli import main; "
            "raise SystemExit(main(sys.argv[3:]))"
        )
        for case, (pairs, flags) in CASES.items():
            result[case] = []
            inputs = {}
            for version in sorted({version for pair in pairs for version in pair}):
                root = source / case / version
                files = pins[case][version]
                expected = {p["url"].rsplit("/", 1)[1]: p["sha256"] for p in files}
                actual = {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in root.glob("*.whl")
                }
                if actual != expected:
                    raise ValueError(f"Unexpected files in {root}")
                inputs[version] = (
                    root if "--matrix" in flags else root / next(iter(expected))
                )
            for old, new in pairs:
                process = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-c",
                        runner,
                        *runtime,
                        str(inputs[old]),
                        str(inputs[new]),
                        *flags,
                        "--format=json",
                    ],
                    check=False,
                    text=True,
                    capture_output=True,
                )
                if process.returncode not in (0, 1):
                    raise ValueError(process.stderr or process.stdout)
                result[case].append(json.loads(process.stdout))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "wheels", type=Path, help="cache from demo/replay.py --download-to"
    )
    parser.add_argument(
        "--cache", type=Path, help="offline archive cache for web/build.py"
    )
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    expected = reports(options.wheels, options.cache)
    if options.check:
        if json.loads(OUTPUT.read_text(encoding="utf-8")) != expected:
            raise SystemExit("Browser examples differ from published CLI reports.")
        print("Browser examples match published CLI reports.")
    else:
        OUTPUT.write_text(
            json.dumps(expected, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
