"""Replay public packaging incidents against SHA-256 pinned wheels. No wheel installs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from wheelwitness.cli import main as wheelwitness
from wheelwitness.reader import read_wheel

LOCK = Path(__file__).with_name("wheels.lock.json")
HOST = "https://files.pythonhosted.org/packages/"
ARM = ("cp312-cp312-manylinux_2_28_aarch64", "cp314-cp314-manylinux_2_28_aarch64")
TEMPLATES = ("ThreeWToolkit/reports/html/report_template.html",
             "ThreeWToolkit/reports/latex/beamerthemepetro.sty")


def stage(pin: dict, directory: Path, source: Path | None) -> None:
    """Copy only the pinned bytes into a fresh directory, excluding unrelated wheels."""
    url, size = pin["url"], pin["size"]
    name = url.rsplit("/", 1)[-1]
    if not url.startswith(HOST) or not re.fullmatch(r"[a-zA-Z0-9_.+-]+\.whl", name):
        raise ValueError("expected a PyPI wheel URL")
    if not 0 < size <= 16 * 1024 * 1024:
        raise ValueError(f"{name}: invalid pinned size")
    if source is not None:
        local = source / name
        if local.is_symlink() or not local.is_file():
            raise ValueError(f"{name}: expected an existing regular file in {source}")
        stream = local.open("rb")
    else:
        stream = urlopen(url, timeout=60)
    with stream:
        data = stream.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError(f"{name}: size or SHA-256 mismatch")
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open("xb") as output:
        output.write(data)


def check(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, saw {actual!r}")


def run(old: Path, new: Path, *flags: str, code: int) -> list[dict]:
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        result = wheelwitness([str(old), str(new), "--format", "json", *flags])
    if result == 2:
        raise ValueError(err.getvalue() or out.getvalue())
    check(result, code, f"{old.name} -> {new.name}")
    report = json.loads(out.getvalue())
    check(report["gate"], "fail" if code else "pass", "JSON gate")
    return report["findings"]


def subjects(findings: list[dict], rule: str) -> list[str]:
    return sorted(f["subject"] for f in findings if f["rule"] == rule)


def single(root: Path, version: str) -> Path:
    wheel, = (root / version).glob("*.whl")
    return wheel


def autobahn(root: Path) -> None:
    # Require the standard CPython ABIs. A cp314t build is a different contract.
    for old, new, missing, losses in [
        ("25.12.1", "25.12.2", ARM, 4),
        ("25.12.2", "26.6.1", ARM[1:], 0),
        ("25.12.2", "26.6.2", ARM[1:], 0),
        ("25.12.2", "26.7.1", (), 0),
        ("26.6.2", "26.7.1", (), 2),
    ]:
        findings = run(root / old, root / new, "--matrix", *["--require-tag=" + t for t in ARM],
                       code=int(bool(missing or losses)))
        check(subjects(findings, "required-tag-missing"), list(missing), new)
        removed = subjects(findings, "wheel-tag-removed")
        check(len(removed), losses, "removed tags")
        check(sum(f["severity"] == "fail" for f in findings), losses + len(missing), "blockers")
        if old == "26.6.2":
            check(removed, [f"cp314-cp314t-manylinux_2_{v}_aarch64" for v in (24, 28)], "ABI change")
        print(f"  {old} -> {new}: missing required tags = {len(missing)}, other tag losses = {losses}")


def mlx(root: Path) -> None:
    old = single(root, "0.31.2")
    stubs = sorted(path for path in read_wheel(old).installed_paths if path.endswith(".pyi"))
    check(len(stubs), 8, "baseline MLX stubs")
    for version, expected in [("0.32.0", stubs), ("0.32.1", [])]:
        new = single(root, version)
        check("mlx/py.typed" in read_wheel(new).typing_markers, True, "typing marker")
        findings = run(old, new, "--python", "3.12", code=int(bool(expected)))
        check(subjects(findings, "typing-stub-removed"), expected, "missing stubs")
        check(sum(f["severity"] == "fail" for f in findings), len(expected), "blockers")
        print(f"  {version}: py.typed present, {len(expected)} missing stubs")


def threewtoolkit(root: Path) -> None:
    for old, new in [("3.2.1", "3.3.0"), ("3.3.0", "3.4.0")]:
        pair = single(root, old), single(root, new)
        run(*pair, code=0)
        findings = run(*pair, *["--require-path=" + p for p in TEMPLATES], code=1)
        check(subjects(findings, "required-path-missing"), list(TEMPLATES), "templates")
        print(f"  {old} -> {new}: default pass, two required templates absent")


def eyedentify3d(root: Path) -> None:
    paths = ["eyedentify3d/model/" + name for name in ("head_model.bioMod", "jaw_s.vtp", "skull_s.vtp")]
    pair = root / "1.0.7", root / "1.0.8"
    expected = ["py3-none-any::" + path for path in paths]
    ordinary = run(*pair, "--matrix", code=0)
    check(subjects(ordinary, "installed-path-removed"), expected, "model file warnings")
    required = run(*pair, "--matrix", *["--require-path=" + path for path in paths], code=1)
    check(subjects(required, "required-path-missing"), expected, "missing model files")
    check(subjects(required, "installed-path-removed"), [], "no duplicate warnings")
    check(sum(f["severity"] == "fail" for f in required), 3, "model file blockers")
    print("  1.0.7 -> 1.0.8: three removed model files, warnings by default and blockers when required")


def hermes(root: Path) -> None:
    reference = single(root, "0.16.0")
    paths = sorted(p for p in read_wheel(reference).installed_paths if p.endswith("/plugin.yaml"))
    check(len(paths), 72, "reference manifests")
    old = single(root, "0.14.0")
    check(any(p.endswith("/plugin.yaml") for p in read_wheel(old).installed_paths), False, "baseline")
    for version in ("0.15.0", "0.15.1", "0.16.0"):
        # An unrelated extra was removed, so the gate alone cannot establish this result.
        findings = run(old, single(root, version), *["--require-path=" + p for p in paths], code=1)
        missing = subjects(findings, "required-path-missing")
        check(missing, [] if version == "0.16.0" else paths, "manifest set")
        check(subjects(findings, "extra-removed"), ["vercel"], "independent failure")
        print(f"  {version}: {len(missing)} missing manifests, vercel extra removed")


def hassette(root: Path) -> None:
    pair = single(root, "0.68.0"), single(root, "0.69.0")
    raw = run(*pair, "--show-asset-paths", code=0)
    grouped = run(*pair, code=0)
    check((len(raw), len(grouped)), (88, 12), "warning counts")
    paths = subjects(grouped, "installed-path-removed")
    check(sum(p.startswith("hassette/cache/") for p in paths), 6, "cache paths")
    check(len(subjects(grouped, "generated-assets-rehashed")), 1, "asset groups")
    print("  0.68.0 -> 0.69.0: 88 warnings grouped to 12, six cache removals retained")


CHECKS = {"autobahn": autobahn, "mlx": mlx, "threewtoolkit": threewtoolkit,
          "hermes-agent": hermes, "hassette": hassette, "eyedentify3d": eyedentify3d}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CHECKS, help="only replay this project (default: all)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--download", action="store_true", help="fetch pinned wheels into temporary storage")
    source.add_argument("--wheel-dir", type=Path, help="offline input tree: PROJECT/VERSION/FILENAME.whl")
    source.add_argument("--download-to", type=Path, help="fetch and keep wheels in a new directory")
    args = parser.parse_args()
    projects = [args.case] if args.case else list(CHECKS)
    pins = json.loads(LOCK.read_text(encoding="utf-8"))
    count = versions = 0
    try:
        with TemporaryDirectory(prefix="ww-") as temp:
            root = args.download_to or Path(temp)
            if args.download_to:
                root.mkdir(parents=True, exist_ok=False)
            for project in projects:
                tasks = []
                with ThreadPoolExecutor(max_workers=4) as pool:
                    for version, files in pins[project].items():
                        relative = Path(project) / version
                        local = args.wheel_dir / relative if args.wheel_dir else None
                        for pin in files:
                            tasks.append(pool.submit(stage, pin, root / relative, local))
                        versions += 1
                    for task in tasks:
                        task.result()
                count += len(tasks)
                print(f"{project}: {len(tasks)} verified wheels")
                CHECKS[project](root / project)
    except (ValueError, OSError) as error:
        print(f"Replay failed: {error}", file=sys.stderr)
        return 1
    noun = "project" if len(projects) == 1 else "projects"
    print(f"Verified {count} wheels from {versions} releases across {len(projects)} {noun}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
