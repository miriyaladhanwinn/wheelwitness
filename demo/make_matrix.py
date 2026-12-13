"""Build an offline matrix example with a missing Linux ARM64 wheel, then restore it."""
import sys
from pathlib import Path

from make_wheels import make_wheel


def build(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=False)
    for folder, version in (("previous", "1.0"), ("candidate", "1.1"), ("repaired", "1.2")):
        make_wheel(root / folder, version, tags="cp312-cp312-win_amd64")
        if folder != "candidate":
            make_wheel(root / folder, version, tags="cp312-cp312-manylinux_2_28_aarch64")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("matrix-demo"))
