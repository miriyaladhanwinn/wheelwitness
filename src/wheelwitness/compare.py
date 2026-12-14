"""Deterministic policy checks for explicit release surface changes."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

from .reader import Wheel, WheelError, _safe_path

DEFAULT_PYTHON = tuple(f"3.{i}.0" for i in range(8, 16))
RULES = frozenset({
    "wheel-tag-removed", "required-tag-missing", "python-target-dropped", "python-spec-changed",
    "entry-point-removed", "entry-point-changed", "extra-removed",
    "typing-marker-removed", "typing-stub-removed", "installed-path-removed", "requirement-added",
    "required-path-missing", "generated-assets-rehashed", "requirement-removed", "version-not-increased", "waiver-unused", "waiver-expired",
})


@dataclass(frozen=True)
class Finding:
    severity: str
    rule: str
    subject: str
    detail: str
    waiver: str | None = None


def _requirement_subject(requirement: str) -> str:
    # Direct references can carry secrets in the authority, path or query.
    # Compare the full normalized reference, but only show the dependency name.
    name, separator, _ = requirement.partition(" @ ")
    return f"{name} @ <direct URL omitted>" if separator else requirement


_ASSET_NAME = re.compile(r"(?P<stem>.+)-[A-Za-z0-9_-]{8}(?P<suffix>\.js|\.css)")


def _asset_names(paths: frozenset[str]) -> dict[tuple[str, str, str], list[str]]:
    """Index hashed JS/CSS under assets/ by directory, logical name, and extension."""
    result: dict[tuple[str, str, str], list[str]] = {}
    for path in paths:
        directory, _, name = path.rpartition("/")
        if directory.rsplit("/", 1)[-1] != "assets":
            continue
        match = _ASSET_NAME.fullmatch(name)
        if match:
            result.setdefault((directory, match["stem"], match["suffix"]), []).append(path)
    return result


def _asset_rotations(before: frozenset[str], after: frozenset[str]) -> tuple[set[str], Counter[str]]:
    older, newer = _asset_names(before), _asset_names(after)
    replacements: set[str] = set()
    counts: Counter[str] = Counter()
    for key in older.keys() & newer.keys():
        old_paths, new_paths = older[key], newer[key]
        if len(old_paths) == len(new_paths) == 1 and old_paths[0] != new_paths[0]:
            replacements.add(old_paths[0])
            counts[key[0]] += 1
    return replacements, counts


def validate_required_path(path: str) -> None:
    """Use the same installed path syntax for CLI and project requirements."""
    try:
        if path.endswith("/") or not path.strip():
            raise WheelError("not a file")
        _safe_path(path)
    except WheelError:
        raise WheelError(f"required path must be an exact relative installed file path: {path!r}") from None


def required_file_findings(after: Wheel, required_paths: tuple[str, ...]) -> list[Finding]:
    """Check candidate files even when there is no previous build of this variant."""
    findings = []
    for path in sorted(set(required_paths)):
        validate_required_path(path)
        if path not in after.installed_paths:
            findings.append(Finding("fail", "required-path-missing", path,
                                    "required installed file is absent from the candidate wheel"))
    return findings


def version_findings(name: str, before: str, after: str) -> list[Finding]:
    if Version(after) <= Version(before):
        return [Finding("warn", "version-not-increased", name, f"{before} → {after}")]
    return []


def compare(before: Wheel, after: Wheel, targets: tuple[str, ...] = DEFAULT_PYTHON, *,
            group_assets: bool = True, required_paths: tuple[str, ...] = ()) -> list[Finding]:
    if before.name != after.name:
        raise WheelError("cannot compare different distribution names")
    if not before.tags & after.tags:
        raise WheelError("wheel compatibility tags do not overlap; compare like-for-like build variants")
    findings = version_findings(after.name, before.version, after.version)
    findings.extend(Finding("fail", "wheel-tag-removed", tag,
                            "candidate wheel no longer advertises this compatibility tag")
                    for tag in before.tags - after.tags)
    findings.extend(required_file_findings(after, required_paths))
    findings.extend(compare_contents(before, after, targets, group_assets, set(required_paths)))
    return sorted(findings, key=lambda f: (f.severity != "fail", f.rule, f.subject))


def compare_contents(before: Wheel, after: Wheel, targets: tuple[str, ...],
                     group_assets: bool, required_paths: set[str]) -> list[Finding]:
    """Compare a matched pair. Release-level and candidate-only checks run separately."""
    findings: list[Finding] = []

    def add(severity, rule, subject, detail):
        findings.append(Finding(severity, rule, subject, detail))

    if before.python != after.python:
        previous, candidate = SpecifierSet(before.python), SpecifierSet(after.python)
        for target in sorted({Version(t) for t in targets}):
            if previous.contains(target) and not candidate.contains(target):
                add("fail", "python-target-dropped", str(target), f"{before.python or 'any'} → {after.python or 'any'}")
        add("warn", "python-spec-changed", after.name, f"{before.python or 'any'} → {after.python or 'any'}; tested target matrix only")
    for key, target in before.entry_points.items():
        candidate = after.entry_points.get(key)
        subject = ":".join(key)
        if candidate is None:
            add("fail", "entry-point-removed", subject, f"previous target: {target}")
        elif candidate != target:
            add("warn", "entry-point-changed", subject, f"{target} → {candidate}")
    for extra in before.extras - after.extras:
        add("fail", "extra-removed", extra, "optional dependency group is absent")
    for path in before.typing_markers - after.typing_markers:
        add("fail", "typing-marker-removed", path, "installed typing marker is absent")
    rotated: set[str] = set()
    if group_assets:
        rotated, counts = _asset_rotations(before.installed_paths, after.installed_paths)
        for directory, count in counts.items():
            add("warn", "generated-assets-rehashed", directory,
                f"{count} JS/CSS asset filename(s) changed hash with a matching logical name; "
                "not a content check; use --show-asset-paths to inspect individual removals")
    for path in before.installed_paths - after.installed_paths - before.typing_markers - rotated:
        if path.endswith(".pyi"):
            add("fail", "typing-stub-removed", path, "installed type stub is absent; type checkers may lose this interface")
        elif path not in required_paths:
            add("warn", "installed-path-removed", path, "installed file is absent; may be an intended refactor")
    for req in {_requirement_subject(r) for r in after.requirements - before.requirements}:
        add("warn", "requirement-added", req, "review new requirement or changed requirement expression")
    for req in {_requirement_subject(r) for r in before.requirements - after.requirements}:
        add("warn", "requirement-removed", req, "review removed requirement or changed requirement expression")
    return findings


@dataclass(frozen=True)
class Waiver:
    rule: str
    subject: str
    reason: str
    expires: date


def load_waivers(path: Path) -> tuple[Waiver, ...]:
    if not path.is_file():
        raise WheelError("waiver policy must be a regular file")
    try:
        with path.open("rb") as stream:
            raw = stream.read(512 * 1024 + 1)
        if len(raw) > 512 * 1024:
            raise ValueError("waiver file exceeds 512 KiB")
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != {"waivers"} or not isinstance(value["waivers"], list):
            raise ValueError("expected an object containing a waivers array")
        policies = []
        keys = set()
        for row in value["waivers"]:
            if (not isinstance(row, dict) or set(row) != {"rule", "subject", "reason", "expires"}
                    or not all(isinstance(x, str) and x.strip() for x in row.values())):
                raise ValueError("waivers require rule, subject, reason, and an ISO expiry date")
            key = row["rule"], row["subject"]
            if key[0] not in RULES - {"waiver-unused", "waiver-expired"} or key in keys:
                raise ValueError("waiver rule is unknown or rule/subject pair is duplicated")
            keys.add(key)
            policies.append(Waiver(*key, row["reason"], date.fromisoformat(row["expires"])))
        return tuple(policies)
    except (OSError, ValueError) as error:
        raise WheelError(f"invalid waiver policy: {error}") from error


def apply_waivers(findings: list[Finding], entries: tuple[Waiver, ...], as_of: date) -> list[Finding]:
    result = list(findings)
    for waiver in entries:
        matches = [i for i, f in enumerate(findings) if (f.rule, f.subject) == (waiver.rule, waiver.subject)]
        if waiver.expires < as_of:
            result.append(Finding("warn", "waiver-expired", f"{waiver.rule}:{waiver.subject}", f"expired {waiver.expires}"))
        elif not matches:
            result.append(Finding("warn", "waiver-unused", f"{waiver.rule}:{waiver.subject}", "no matching finding"))
        else:
            for i in matches:
                result[i] = replace(result[i], waiver=waiver.reason)
    return sorted(result, key=lambda f: (f.waiver is not None, f.severity != "fail", f.rule, f.subject))


def parse_python(value: str) -> str:
    try:
        version = Version(value)
        if (version.epoch or version.dev is not None or version.pre is not None or version.post is not None
                or version.local is not None or len(version.release) not in (2, 3)):
            raise InvalidVersion(value)
        return ".".join(map(str, (*version.release, 0)[:3]))
    except InvalidVersion as error:
        raise ValueError(f"Python target must be a stable MAJOR.MINOR[.PATCH]: {value!r}") from error
