"""Check repository-relative Markdown links, files and heading anchors without network access."""

from __future__ import annotations

import posixpath
import re
import subprocess
from functools import cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = (
    "https://github.com/miriyaladhanwinn/wheelwitness/blob/main/",
    "https://github.com/miriyaladhanwinn/wheelwitness/tree/main/",
    "https://raw.githubusercontent.com/miriyaladhanwinn/wheelwitness/main/",
)
LINK = re.compile(r"\]\(([^\s)]+)\)")
FENCE = re.compile(r"\s*(?:```|~~~)")


def prose(text: str):
    fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            yield number, line


def anchors(path: Path) -> set[str]:
    result = set()
    for _, line in prose(path.read_text(encoding="utf-8")):
        if heading := re.match(r"^#{1,6}\s+(.+)", line):
            base = re.sub(r"[^\w -]", "", heading[1].lower().strip()).replace(" ", "-")
            slug = base
            index = 0
            while slug in result:
                index += 1
                slug = f"{base}-{index}"
            result.add(slug)
    return result


def target(source: str, href: str) -> tuple[str, str] | None:
    for prefix in PREFIXES:
        if href.startswith(prefix):
            source = "README.md"
            href = href[len(prefix):]
            break
    link = urlsplit(href)
    if link.scheme or link.netloc:
        return None
    path = unquote(link.path)
    if not path:
        dest = source
    elif path.startswith("/"):
        dest = path.lstrip("/")
    else:
        dest = posixpath.join(posixpath.dirname(source), path)
    return posixpath.normpath(dest), unquote(link.fragment)


def check(root: Path, files: set[str]) -> list[str]:
    problems = []
    headings = cache(anchors)
    dirs = {parent.as_posix() for file in files for parent in Path(file).parents}
    for name in sorted(files):
        if not name.endswith(".md"):
            continue
        for number, line in prose((root / name).read_text(encoding="utf-8")):
            for href in LINK.findall(line):
                resolved = target(name, href)
                if resolved is None:
                    continue
                dest, fragment = resolved
                if dest in dirs:
                    if not fragment:
                        continue
                    dest = posixpath.join(dest, "README.md")
                if dest not in files:
                    problems.append(f"{name}:{number}: missing repository path {dest}")
                elif fragment and dest.endswith(".md") and fragment not in headings(root / dest):
                    problems.append(f"{name}:{number}: no heading {fragment!r} in {dest}")
    return problems


if __name__ == "__main__":
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0")
    files = {name for name in names if name and (ROOT / name).is_file()}
    errors = check(ROOT, files)
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified internal links across {sum(name.endswith('.md') for name in files)} Markdown files.")
