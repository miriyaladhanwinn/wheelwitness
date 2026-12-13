"""Stage two exact public PyPI releases for an offline WheelWitness matrix comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

MAX_JSON = 4 * 1024 * 1024
MAX_DOWNLOAD = 256 * 1024 * 1024
MAX_FILES = 128
AGENT = "WheelWitness public trial (+https://github.com/miriyaladhanwinn/wheelwitness)"


class NoRedirect(HTTPRedirectHandler):
    """Only read the exact index and file URLs that we validated."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url: str, limit: int) -> bytes:
    request = Request(url, headers={"User-Agent": AGENT})
    try:
        with build_opener(NoRedirect).open(request, timeout=45) as response:
            data = response.read(limit + 1)
    except HTTPError as error:
        raise ValueError(f"PyPI returned HTTP {error.code}. Check the exact public project and versions.") from error
    if len(data) > limit:
        raise ValueError("PyPI response exceeded its size limit")
    return data


def release(project: str, version: Version, tag: str) -> dict:
    url = f"https://pypi.org/pypi/{project}/{quote(str(version), safe='')}/json"
    document = json.loads(fetch(url, MAX_JSON))
    info = document["info"]
    if canonicalize_name(info["name"]) != project or Version(info["version"]) != version:
        raise ValueError("PyPI returned a different project or version")
    files = []
    skipped = {"yanked": 0, "other_tags": 0}
    seen = set()
    for item in document["urls"]:
        if item["packagetype"] != "bdist_wheel":
            continue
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


def stage(project: str, before: str, after: str, output: Path, tag: str = "") -> dict:
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new output directory")
    if len(project) > 200 or max(len(before), len(after)) > 128:
        raise ValueError("Project or version is too long")
    project = canonicalize_name(project, validate=True)
    old, new = Version(before), Version(after)
    if old == new:
        raise ValueError("Choose two different versions")
    if tag and not re.fullmatch("[a-z0-9_]+-[a-z0-9_]+-[a-z0-9_]+", tag, re.IGNORECASE | re.ASCII):
        raise ValueError("Use one expanded interpreter-abi-platform tag or omit --tag")
    tag = tag.lower()
    manifest = {"project": project, "tag": tag or None, "previous": release(project, old, tag),
                "candidate": release(project, new, tag)}
    files = [item for side in ("previous", "candidate") for item in manifest[side]["files"]]
    if len(files) > MAX_FILES or sum(item["size"] for item in files) > MAX_DOWNLOAD:
        raise ValueError("Trial exceeds 128 wheels or 256 MiB combined. Narrow it with --tag or stage files manually.")
    # No partial releases at the requested destination if a download fails.
    with TemporaryDirectory(dir=output.parent) as temporary:
        root = Path(temporary)
        for side in ("previous", "candidate"):
            folder = root / side
            folder.mkdir()
            for item in manifest[side]["files"]:
                data = fetch(item["url"], item["size"])
                if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
                    raise ValueError(f"Size or SHA-256 mismatch for {item['filename']}")
                (folder / item["filename"]).write_bytes(data)
        (root / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        output.mkdir()
        for path in root.iterdir():
            path.rename(output / path.name)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", help="public PyPI distribution name")
    parser.add_argument("before", help="exact baseline version")
    parser.add_argument("after", help="exact candidate version")
    parser.add_argument("output", type=Path, help="new directory under an existing parent")
    parser.add_argument("--tag", default="", help="only select wheels advertising this exact tag on both sides")
    args = parser.parse_args()
    try:
        manifest = stage(args.project, args.before, args.after, args.output, args.tag)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Cannot stage public releases: {error}", file=sys.stderr)
        return 2
    print(f"Verified {manifest['project']} wheels against PyPI metadata. Filter = {manifest['tag'] or 'all tags'}")
    for side in ("previous", "candidate"):
        entry = manifest[side]
        print(f"  {entry['version']}: {len(entry['files'])} wheels, skipped {entry['skipped']['yanked']} yanked "
              f"and {entry['skipped']['other_tags']} outside the tag filter")
    print(f"Saved file URLs, sizes and SHA-256 hashes in {args.output / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
