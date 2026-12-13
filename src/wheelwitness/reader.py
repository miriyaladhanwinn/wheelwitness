"""Bounded reads of wheel packaging metadata. Never extracts or imports a wheel."""
from __future__ import annotations

import configparser
import re
import stat
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.tags import parse_tag
from packaging.utils import (
    InvalidWheelFilename,
    canonicalize_name,
    parse_wheel_filename,
)
from packaging.version import InvalidVersion, Version

MAX_ENTRIES = 100_000
MAX_METADATA = 4 * 1024 * 1024
DIST_INFO = re.compile(r"^[^/]+\.dist-info$")


class WheelError(ValueError):
    """An input is not a wheel this checker can safely interpret."""


@dataclass(frozen=True)
class Wheel:
    name: str
    version: str
    tags: frozenset[str]
    python: str
    requirements: frozenset[str]
    extras: frozenset[str]
    entry_points: dict[tuple[str, str], str]
    installed_paths: frozenset[str]
    typing_markers: frozenset[str]


def _safe_path(name: str) -> list[str]:
    parts = name.rstrip("/").split("/")
    if not parts or any(
        p in ("", ".", "..") or any(c in p for c in ("\\", ":", "\x00"))
        or any(ord(c) < 32 for c in p)
        for p in parts
    ):
        raise WheelError(f"unsafe archive member name: {name!r}")
    return parts


def _read(archive: ZipFile, name: str) -> bytes:
    try:
        item = archive.getinfo(name)
    except KeyError as error:
        raise WheelError(f"missing {name.rsplit('/', 1)[-1]}") from error
    if item.file_size > MAX_METADATA:
        raise WheelError(f"metadata exceeds 4 MiB: {name.rsplit('/', 1)[-1]}")
    with archive.open(item) as member:
        data = member.read(MAX_METADATA + 1)
    if len(data) > MAX_METADATA:
        raise WheelError(f"metadata exceeds 4 MiB: {name.rsplit('/', 1)[-1]}")
    return data


def _header(message, key: str, default=None):
    values = message.get_all(key, [])
    if len(values) > 1:
        raise WheelError(f"ambiguous repeated {key} metadata")
    return str(values[0]).strip() if values else default


def _requirements(values) -> frozenset[str]:
    results = set()
    for value in values:
        try:
            req = Requirement(str(value))
        except InvalidRequirement:
            raise WheelError("invalid Requires-Dist metadata; details omitted") from None
        normalized = canonicalize_name(req.name)
        if req.extras:
            normalized += "[" + ",".join(sorted(canonicalize_name(x) for x in req.extras)) + "]"
        normalized += " @ " + req.url if req.url else str(req.specifier)
        if req.marker:
            normalized += "; " + str(req.marker)
        results.add(normalized)
    return frozenset(results)


def _installed(parts: list[str]) -> str | None:
    if parts[0].endswith(".dist-info"):
        return None
    if parts[0].endswith(".data"):
        if len(parts) < 3:
            raise WheelError("invalid installed data path")
        scheme, tail = parts[1], "/".join(parts[2:])
        if scheme in ("purelib", "platlib"):
            return tail
        if scheme not in ("headers", "scripts", "data"):
            raise WheelError(f"unknown install scheme: {scheme!r}")
        return f"@{scheme}/{tail}"
    return "/".join(parts)


def read_wheel(path: Path) -> Wheel:
    if not path.is_file():
        raise WheelError("wheel file does not exist or is not regular")
    try:
        expected_name, expected_version, _, filename_tags = parse_wheel_filename(path.name)
        with ZipFile(path) as archive:
            items = archive.infolist()
            if len(items) > MAX_ENTRIES:
                raise WheelError("archive exceeds 100,000 members")
            files: set[str] = set()
            roots: set[str] = set()
            installed: set[str] = set()
            for item in items:
                parts = _safe_path(item.orig_filename)
                if stat.S_ISLNK(item.external_attr >> 16):
                    raise WheelError("wheel contains a symbolic link")
                if DIST_INFO.fullmatch(parts[0]):
                    roots.add(parts[0])
                if item.is_dir():
                    continue
                if item.filename in files:
                    raise WheelError(f"duplicate archive member: {item.filename!r}")
                files.add(item.filename)
                normalized = _installed(parts)
                if normalized:
                    if normalized in installed:
                        raise WheelError(f"duplicate installed path: {normalized!r}")
                    installed.add(normalized)
            if len(roots) != 1:
                raise WheelError("wheel must contain exactly one top-level .dist-info directory")
            root = roots.pop()
            folder_name, sep, folder_version = root.removesuffix(".dist-info").rpartition("-")
            if not sep or canonicalize_name(folder_name) != expected_name or Version(folder_version) != expected_version:
                raise WheelError(".dist-info directory disagrees with the wheel filename")
            if root + "/RECORD" not in files:
                raise WheelError("missing RECORD")
            metadata = BytesParser(policy=policy.default).parsebytes(_read(archive, root + "/METADATA"))
            whl = BytesParser(policy=policy.default).parsebytes(_read(archive, root + "/WHEEL"))
            name, version = _header(metadata, "Name"), _header(metadata, "Version")
            if not name or not version:
                raise WheelError("wheel METADATA is missing Name or Version")
            if canonicalize_name(name) != expected_name or Version(version) != expected_version:
                raise WheelError("wheel filename and metadata disagree on distribution name or version")
            version_tag = _header(whl, "Wheel-Version")
            if not version_tag or not re.fullmatch(r"1\.\d+", version_tag):
                raise WheelError("unsupported or missing Wheel-Version")
            internal_tags = frozenset(str(tag) for tag in filename_tags)
            declared = frozenset(str(tag) for v in whl.get_all("Tag", []) for tag in parse_tag(str(v)))
            if declared != internal_tags:
                raise WheelError("wheel filename and internal compatibility tags disagree")
            entries: dict[tuple[str, str], str] = {}
            entry_file = root + "/entry_points.txt"
            if entry_file in files:
                config = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=True)
                config.optionxform = str
                try:
                    config.read_string(_read(archive, entry_file).decode("utf-8"))
                except configparser.Error:
                    raise WheelError("invalid entry_points.txt format; details omitted") from None
                if config.defaults():
                    raise WheelError("entry_points.txt may not contain defaults")
                entries = {(group, key): value.strip() for group in config.sections() for key, value in config.items(group)}
            return Wheel(expected_name, str(expected_version), internal_tags,
                         str(SpecifierSet(_header(metadata, "Requires-Python", ""))),
                         _requirements(metadata.get_all("Requires-Dist", [])),
                         frozenset(canonicalize_name(str(x).strip()) for x in metadata.get_all("Provides-Extra", [])),
                         entries, frozenset(installed),
                         frozenset(p for p in installed if p.rsplit("/", 1)[-1] == "py.typed"))
    except WheelError:
        raise
    except (BadZipFile, OSError, configparser.Error, UnicodeError, InvalidRequirement, InvalidSpecifier,
            InvalidVersion, InvalidWheelFilename, RuntimeError, ValueError) as error:
        raise WheelError(str(error)) from error
