"""Pure PyPI input and file checks shared by the local helper and browser trial."""

from __future__ import annotations

import re
from urllib.parse import quote, unquote, urlsplit

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


def validate_project(project: str, tag: str) -> tuple[str, str]:
    if len(project) > 200 or len(tag) > 255:
        raise ValueError("Project, version or tag is too long")
    project = canonicalize_name(project, validate=True)
    if tag and not re.fullmatch("[a-z0-9_]+-[a-z0-9_]+-[a-z0-9_]+", tag, re.IGNORECASE | re.ASCII):
        raise ValueError("Use one expanded interpreter-abi-platform tag or omit --tag")
    return project, tag.lower()


def validate_baseline(project: str, before: str, tag: str) -> tuple[str, Version, str]:
    if len(before) > 128:
        raise ValueError("Project, version or tag is too long")
    project, tag = validate_project(project, tag)
    return project, Version(before), tag


def validate(project: str, before: str, after: str, tag: str) -> tuple[str, Version, Version, str]:
    project, old, tag = validate_baseline(project, before, tag)
    if len(after) > 128:
        raise ValueError("Project or version is too long")
    new = Version(after)
    if old == new:
        raise ValueError("Choose two different versions")
    return project, old, new, tag


def index_url(project: str, version: Version) -> str:
    return f"https://pypi.org/pypi/{project}/{quote(str(version), safe='')}/json"


def parse_release(document: dict, project: str, version: Version, tag: str) -> dict:
    url = index_url(project, version)
    info = document["info"]
    if not isinstance(document["urls"], list):
        raise TypeError("Invalid list of files in PyPI response")
    if not isinstance(info["name"], str) or not isinstance(info["version"], str):
        raise TypeError("Invalid project name or version in PyPI response")
    if canonicalize_name(info["name"]) != project or Version(info["version"]) != version:
        raise ValueError("PyPI returned a different project or version")
    files = []
    skipped = {"yanked": 0, "other_tags": 0}
    seen = set()
    for item in document["urls"]:
        if item["packagetype"] != "bdist_wheel":
            continue
        if not isinstance(item["yanked"], bool):
            raise TypeError("Invalid yanked status in PyPI response")
        if item["yanked"]:
            skipped["yanked"] += 1
            continue
        name = item["filename"]
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.!+-]{1,250}\.whl", name):
            raise ValueError("Invalid wheel filename in PyPI response")
        dist, parsed, _, tags = parse_wheel_filename(name)
        if dist != project or parsed != version:
            raise ValueError(f"Unexpected distribution or version in {name}")
        if tag and tag not in {str(value) for value in tags}:
            skipped["other_tags"] += 1
            continue
        if name.casefold() in seen:
            raise ValueError(f"Duplicate wheel filename in PyPI response for {version}")
        seen.add(name.casefold())
        if not isinstance(item["url"], str):
            raise TypeError("Invalid file URL in PyPI response")
        address = urlsplit(item["url"])
        if (address.scheme != "https" or address.netloc != "files.pythonhosted.org"
                or not address.path.startswith("/packages/") or address.query or address.fragment
                or unquote(address.path.rsplit("/", 1)[-1]) != name):
            raise ValueError(f"Unexpected PyPI file URL for {name}")
        size, digest = item["size"], item["digests"]["sha256"]
        if type(size) is not int or size <= 0 or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid size or SHA-256 for {name}")
        files.append({"filename": name, "url": item["url"], "size": size, "sha256": digest})
    if not files:
        raise ValueError(f"No matching, non-yanked wheels for {project} {version}. Check the tag or try the full matrix.")
    return {"version": str(version), "source": url, "skipped": skipped,
            "files": sorted(files, key=lambda item: item["filename"])}
