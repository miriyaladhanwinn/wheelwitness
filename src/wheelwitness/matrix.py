"""Match release wheels by exact, expanded compatibility tags, independent of host."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path

from .compare import (
    DEFAULT_PYTHON,
    Finding,
    compare_contents,
    required_file_findings,
    version_findings,
)
from .reader import Wheel, WheelError, read_wheel

MAX_WHEELS = 512
MAX_PATHS = 1_000_000
SIMPLE_TAG = re.compile(r"[a-z0-9_]+-[a-z0-9_]+-[a-z0-9_]+", re.ASCII | re.IGNORECASE)


@dataclass(frozen=True)
class Release:
    name: str
    version: str
    wheels: dict[str, Wheel]
    by_tag: dict[str, str]


def read_release(directory: Path) -> Release:
    """Require one unambiguous, flat set of wheels for one distribution and version."""
    if not directory.is_dir():
        raise WheelError(f"expected a wheel directory: {directory}")
    paths = []
    try:
        for path in directory.iterdir():
            if path.name.endswith(".whl"):
                paths.append(path)
                if len(paths) > MAX_WHEELS:
                    raise WheelError(f"matrix exceeds {MAX_WHEELS} wheels per release")
    except OSError as error:
        raise WheelError(f"cannot read wheel directory: {directory}") from error
    if not paths:
        raise WheelError(f"no .whl files at directory root: {directory}")

    wheels: dict[str, Wheel] = {}
    by_tag: dict[str, str] = {}
    identity = None
    path_count = 0
    for path in sorted(paths, key=lambda p: p.name):
        if path.is_symlink() or not path.is_file():
            raise WheelError(f"expected a regular, non-symlink wheel: {path.name}")
        try:
            wheel = read_wheel(path)
        except WheelError as error:
            raise WheelError(f"{path.name}: {error}") from error
        path_count += len(wheel.installed_paths)
        if path_count > MAX_PATHS:
            raise WheelError(f"matrix exceeds {MAX_PATHS:,} installed paths per release")
        if identity is None:
            identity = (wheel.name, wheel.version)
        if identity != (wheel.name, wheel.version):
            raise WheelError(f"expected one distribution and version per directory, found {path.name}")
        for tag in sorted(wheel.tags):
            if tag in by_tag:
                raise WheelError(f"ambiguous tag {tag} in {by_tag[tag]} and {path.name}; "
                                 "stage one build per tag")
            by_tag[tag] = path.name
        wheels[path.name] = wheel
    return Release(*identity, wheels, by_tag)


def _scoped(finding: Finding, tags: list[str]) -> Finding:
    # Version-independent subjects keep waivers exact and specific to these variants.
    return replace(finding, subject=f"{','.join(tags)}::{finding.subject}")


def compare_releases(before: Release, after: Release, targets: tuple[str, ...] = DEFAULT_PYTHON, *,
                     group_assets: bool = True, required_paths: tuple[str, ...] = (),
                     required_tags: tuple[str, ...] = ()) -> tuple[list[Finding], dict]:
    if before.name != after.name:
        raise WheelError("cannot compare different distribution names")
    required = set()
    for tag in required_tags:
        if not SIMPLE_TAG.fullmatch(tag):
            raise WheelError(f"expected one exact interpreter-abi-platform tag: {tag!r}")
        required.add(tag.lower())

    findings = version_findings(after.name, before.version, after.version)
    lost = before.by_tag.keys() - after.by_tag.keys()
    added = after.by_tag.keys() - before.by_tag.keys()
    for tag in lost - required:
        findings.append(Finding("fail", "wheel-tag-removed", tag,
                                f"no candidate advertises this tag from {before.by_tag[tag]}"))
    for tag in required - after.by_tag.keys():
        findings.append(Finding("fail", "required-tag-missing", tag,
                                "no candidate wheel advertises this required tag"))

    # Candidate-only checks run exactly once, even on new variants and merged wheels.
    for wheel in after.wheels.values():
        for finding in required_file_findings(wheel, required_paths):
            findings.append(_scoped(finding, sorted(wheel.tags)))

    # A compressed wheel can split across multiple files (or the reverse).
    # Compare each distinct pair once, and evaluate tag losses across the whole set.
    pairs: dict[tuple[str, str], list[str]] = {}
    for tag in sorted(before.by_tag.keys() & after.by_tag.keys()):
        pair = before.by_tag[tag], after.by_tag[tag]
        pairs.setdefault(pair, []).append(tag)
    paths = set(required_paths)
    for (old, new), tags in pairs.items():
        changes = compare_contents(before.wheels[old], after.wheels[new], targets, group_assets, paths)
        findings.extend(_scoped(change, tags) for change in changes)

    matrix = {
        "baseline_wheels": list(before.wheels),
        "candidate_wheels": list(after.wheels),
        "added_tags": sorted(added),
        "removed_tags": sorted(lost),
        "required_tags": sorted(required),
        "pairs": [{"baseline": old, "candidate": new, "tags": tags}
                  for (old, new), tags in pairs.items()],
    }
    return sorted(findings, key=lambda f: (f.severity != "fail", f.rule, f.subject)), matrix
