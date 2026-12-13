"""Replay MLX issue #3916 against original, checksum-verified wheel files."""
import hashlib
import sys
from pathlib import Path

from wheelwitness.compare import compare
from wheelwitness.reader import read_wheel

HASHES = {
    "0.31.2": "edb9797db7d852477ca1c99708058654ee860d4148fe5765f0d55528e2b1aa22",
    "0.32.0": "e5f778001562ccce26cf6e5be1050d2afc78e2902bad206201ab9f5a6d0f886a",
    "0.32.1": "57ff5360a4bd1f78aa59a39723fdc7391772849c8b148fa34d936f9bdaa9ba05",
}


def verified_wheel(folder, version):
    path = folder / f"mlx-{version}-cp312-cp312-macosx_15_0_arm64.whl"
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != HASHES[version]:
        raise SystemExit(f"SHA-256 mismatch: {path.name}")
    return read_wheel(path)


def main(folder):
    baseline = verified_wheel(folder, "0.31.2")
    for version, expected in (("0.32.0", 8), ("0.32.1", 0)):
        result = compare(baseline, verified_wheel(folder, version), ("3.12.0",))
        blockers = [f for f in result if f.severity == "fail"]
        stubs = [f for f in blockers if f.rule == "typing-stub-removed"]
        if len(stubs) != expected or len(blockers) != expected:
            raise SystemExit(f"Unexpected policy result for MLX {version}: {blockers}")
        print(f"MLX {version}: {'BLOCK' if blockers else 'PASS'} ({len(stubs)} missing type stubs)")
        for finding in stubs:
            print(f"  {finding.subject}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {Path(sys.argv[0]).name} WHEELS_DIRECTORY")
    main(Path(sys.argv[1]))
