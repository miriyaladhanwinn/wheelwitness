"""Stage the public site with fixed, same-origin Python runtime files."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ASSETS = {
    "pyodide-314.0.8.tgz": (
        "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz",
        "sha512-74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ==",
    ),
    "packaging-26.4-py3-none-any.whl": (
        (
            "https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/"
            "packaging-26.4-py3-none-any.whl"
        ),
        "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2",
    ),
    "wheelwitness-0.1.5-py3-none-any.whl": (
        (
            "https://github.com/miriyaladhanwinn/wheelwitness/releases/download/v0.1.5/"
            "wheelwitness-0.1.5-py3-none-any.whl"
        ),
        "e1b2e820cde77bc9039959802c1b54fb84bbda7d7d9e7c8ae8e7e66201facc02",
    ),
    "pyodide-LICENSE.txt": (
        "https://raw.githubusercontent.com/pyodide/pyodide/314.0.8/LICENSE",
        "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5",
    ),
    "cpython-LICENSE.txt": (
        "https://raw.githubusercontent.com/python/cpython/v3.14.2/LICENSE",
        "b0e25a78cffb43f4d92de8b61ccfa1f1f98ecbc22330b54b5251e7b6ba010231",
    ),
}


def verified(name: str, cache: Path | None) -> bytes:
    url, expected = ASSETS[name]
    with (cache / name).open("rb") if cache else urlopen(url, timeout=60) as f:
        data = f.read(10 * 1024 * 1024)
    actual = hashlib.sha256(data).hexdigest()
    if expected.startswith("sha512-"):
        actual = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if actual != expected:
        raise ValueError(f"unexpected digest for {name}")
    return data


def build(output: Path, cache: Path | None) -> None:
    shutil.copytree(HERE / "public", output)
    runtime = output / "runtime"
    runtime.mkdir()
    # Only the public PyPI page uses this helper. Do not mount it in the local worker.
    with ZipFile(runtime / "trial.zip", "w") as bundle:
        for source in (HERE / "pypi_bridge.py", HERE.parent / "demo/pypi_manifest.py"):
            bundle.write(source, arcname=source.name)
    for name in ASSETS:
        data = verified(name, cache)
        if name.endswith(".tgz"):
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                for entry in (
                    "pyodide.mjs",
                    "pyodide.asm.mjs",
                    "pyodide.asm.wasm",
                    "python_stdlib.zip",
                    "pyodide-lock.json",
                ):
                    member = archive.extractfile("package/" + entry)
                    if member is None:
                        raise ValueError(f"missing runtime member {entry}")
                    (runtime / entry).write_bytes(member.read())
        elif name.endswith(".whl"):
            package = name.split("-")[0]
            (runtime / f"{package}.zip").write_bytes(data)
            with ZipFile(io.BytesIO(data)) as wheel:
                for entry in wheel.namelist():
                    if ".dist-info/licenses/LICENSE" in entry:
                        (runtime / f"{package}-{Path(entry).name}.txt").write_bytes(
                            wheel.read(entry)
                        )
        else:
            (runtime / name).write_bytes(data)
    # Use the same verified packaging archive even on a clean Python installation.
    subprocess.run(
        [
            sys.executable,
            "-S",
            str(HERE.parent / "demo/make_wheels.py"),
            str(output / "sample"),
        ],
        env={**os.environ, "PYTHONPATH": str((runtime / "packaging.zip").resolve())},
        check=True,
    )
    print(f"Built {output} with verified WheelWitness 0.1.5 and Pyodide 314.0.8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new site directory")
    parser.add_argument("--cache", type=Path, help="existing offline build inputs")
    options = parser.parse_args()
    build(options.output, options.cache)
