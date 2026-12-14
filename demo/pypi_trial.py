"""Stage two exact public PyPI releases for an offline WheelWitness matrix comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from packaging.version import Version

if __package__:
    from .pypi_manifest import index_url, parse_release, validate
else:
    from pypi_manifest import index_url, parse_release, validate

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
    except HTTPException as error:
        raise ValueError("PyPI returned an incomplete or invalid HTTP response.") from error
    if len(data) > limit:
        raise ValueError("PyPI response exceeded its size limit")
    return data


def release(project: str, version: Version, tag: str) -> dict:
    document = json.loads(fetch(index_url(project, version), MAX_JSON))
    return parse_release(document, project, version, tag)


def check_limits(files: list[dict]) -> None:
    if len(files) > MAX_FILES or sum(item["size"] for item in files) > MAX_DOWNLOAD:
        raise ValueError("Trial exceeds 128 wheels or 256 MiB combined. Narrow the tag selection or stage files manually.")


def download_verified(files: list[dict], folder: Path) -> None:
    """Write into a new temporary directory owned by the caller."""
    check_limits(files)
    folder.mkdir()
    for item in files:
        data = fetch(item["url"], item["size"])
        if len(data) != item["size"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Size or SHA-256 mismatch for {item['filename']}")
        (folder / item["filename"]).write_bytes(data)


def stage(project: str, before: str, after: str, output: Path, tag: str = "") -> dict:
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new output directory")
    project, old, new, tag = validate(project, before, after, tag)
    manifest = {"project": project, "tag": tag or None, "previous": release(project, old, tag),
                "candidate": release(project, new, tag)}
    files = [item for side in ("previous", "candidate") for item in manifest[side]["files"]]
    check_limits(files)
    # No partial releases at the requested destination if a download fails.
    with TemporaryDirectory(dir=output.parent) as temporary:
        root = Path(temporary)
        for side in ("previous", "candidate"):
            download_verified(manifest[side]["files"], root / side)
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
