"""Explicit, read-only release policy from a [tool.wheelwitness] table."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from .compare import parse_python, validate_required_path
from .matrix import SIMPLE_TAG
from .reader import WheelError

MAX_BYTES = 1024 * 1024
KEYS = frozenset({"required-paths", "required-tags", "python-targets", "strict"})


@dataclass(frozen=True)
class Policy:
    paths: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()
    strict: bool = False


def _strings(table: dict, key: str) -> tuple[str, ...]:
    if key not in table:
        return ()
    values = table[key]
    if (not isinstance(values, list) or not 1 <= len(values) <= 1024
            or any(not isinstance(value, str) or not value or value != value.strip() for value in values)):
        raise ValueError(f"{key} must contain 1 to 1024 non-empty strings without surrounding whitespace")
    return tuple(dict.fromkeys(values))


def load_policy(path: Path) -> Policy:
    """Never search parent directories, interpret project code or follow config includes."""
    try:
        if not path.is_file():
            raise ValueError("expected a regular TOML file for the WheelWitness configuration")
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    except OSError as error:
        raise ValueError("cannot read the WheelWitness configuration file") from error
    if len(raw) > MAX_BYTES:
        raise ValueError("WheelWitness configuration file exceeds 1 MiB")
    try:
        document = tomllib.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        # Parser diagnostics may echo unrelated private project metadata.
        raise ValueError("invalid TOML configuration, check UTF-8, syntax and duplicate keys") from error
    tool = document.get("tool")
    table = tool.get("wheelwitness") if isinstance(tool, dict) else None
    if not isinstance(table, dict) or not table:
        raise ValueError("expected a non-empty [tool.wheelwitness] table")
    if table.keys() - KEYS:
        raise ValueError("unknown [tool.wheelwitness] setting, allowed keys are " + ", ".join(sorted(KEYS)))
    strict = table.get("strict", False)
    if not isinstance(strict, bool):
        raise WheelError("strict must be a TOML boolean")
    paths = _strings(table, "required-paths")
    for value in paths:
        validate_required_path(value)
    tags = _strings(table, "required-tags")
    if any(not SIMPLE_TAG.fullmatch(tag) for tag in tags):
        raise ValueError("required-tags must contain exact interpreter-abi-platform tags")
    targets = _strings(table, "python-targets")
    return Policy(paths, tuple(tag.lower() for tag in tags), tuple(map(parse_python, targets)), strict)
