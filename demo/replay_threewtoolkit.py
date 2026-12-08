"""Verify and replay the ThreeWToolkit required-file case without installing its wheels."""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from wheelwitness.cli import main as compare_wheels

FILES = (
    ("threewtoolkit-3.2.1-py3-none-any.whl",
     "b1/e1/f9f99dc56d7810d9853a13801363f8c0a331cbe6de57f6e257106da8d5b1",
     "adf269ef8090889836fcf20ba8c9d33b112250c1afb4a422e799b5c76ff163cd"),
    ("threewtoolkit-3.3.0-py3-none-any.whl",
     "5d/99/9e3df5062b85c87cc4293c1295711acf473215008c4734b54ecbbd87d7ac",
     "5533ef1f3c82becf4529c15fecc71a72a5357755404348a9285ce49f30aff9e1"),
)
REQUIRED = (
    "ThreeWToolkit/reports/html/report_template.html",
    "ThreeWToolkit/reports/latex/beamerthemepetro.sty",
)
MAX_BYTES = 1024 * 1024


def verify_wheels(directory: Path, download: bool) -> list[str]:
    paths = []
    for filename, bucket, expected in FILES:
        path = directory / filename
        if download:
            url = f"https://files.pythonhosted.org/packages/{bucket}/{filename}"
            with urlopen(url, timeout=20) as stream:
                data = stream.read(MAX_BYTES + 1)
        else:
            if not path.is_file():
                raise ValueError(f"{filename}: expected a regular wheel file")
            with path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or sha256(data).hexdigest() != expected:
            raise ValueError(f"{filename}: size or SHA-256 does not match the pinned artifact")
        if download:
            path.write_bytes(data)
        paths.append(str(path))
    return paths


def replay(paths: list[str]) -> None:
    required_args = [f"--require-path={path}" for path in REQUIRED]
    for expected, extra in ((0, []), (1, required_args)):
        output, errors = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = compare_wheels([*paths, "--format", "json", *extra])
        if code != expected:
            raise ValueError(f"expected policy exit {expected}, got {code}: {output.getvalue() or errors.getvalue()}")
        findings = json.loads(output.getvalue())["findings"]
        missing = sorted(f["subject"] for f in findings if f["rule"] == "required-path-missing")
        if missing != (sorted(REQUIRED) if extra else []):
            raise ValueError(f"unexpected required-path findings: {missing}")
        print(f"{'Required-file policy' if extra else 'Ordinary comparison'}: exit {code}")
        for path in missing:
            print(f"  missing {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel-dir", type=Path, help="use existing verified wheels; make no network requests")
    opts = parser.parse_args()
    try:
        if opts.wheel_dir is None:
            with TemporaryDirectory(prefix="wheelwitness-replay-") as directory:
                replay(verify_wheels(Path(directory), download=True))
        else:
            replay(verify_wheels(opts.wheel_dir, download=False))
    except (OSError, ValueError) as error:
        print(f"ThreeWToolkit replay: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
