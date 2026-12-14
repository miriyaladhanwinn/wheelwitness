"""Stage an existing attested GitHub release for a manual PyPI preview or upload."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import tomllib

REPO = "miriyaladhanwinn/wheelwitness"


def gh(*args: str) -> str:
    """Keep API and verification errors distinct from a successful lookup with no release."""
    return subprocess.run(
        ["gh", *args], check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8", timeout=90
    ).stdout.strip()


def validate_version(project: dict, version: str) -> None:
    if (
        project.get("name") != "wheelwitness"
        or project.get("version") != version
        or not re.fullmatch(r"[0-9][0-9a-zA-Z_.!+-]{0,99}", version)
    ):
        raise ValueError("Expected wheelwitness and an exact version matching pyproject.toml.")


def select(project: dict, version: str, target: Path) -> bool:
    """Return False only after a successful lookup finds no matching release."""
    validate_version(project, version)
    if target.exists() or target.is_symlink():
        raise ValueError("Use a new distribution directory.")
    tag = f"v{version}"
    releases = gh("api", f"repos/{REPO}/releases?per_page=100", "--paginate", "--jq", ".[].tag_name")
    if tag not in releases.splitlines():
        print(f"No GitHub release for {tag}. Build distributions from this checkout.")
        return False

    commit = gh("api", f"repos/{REPO}/commits/{tag}", "--jq", ".sha")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"Could not resolve {tag} to a commit.")
    wheel = f"wheelwitness-{version}-py3-none-any.whl"
    source = f"wheelwitness-{version}.tar.gz"
    names = ("SHA256SUMS", wheel, source)
    with TemporaryDirectory(dir=target.parent) as staging:
        root = Path(staging)
        patterns = [part for name in names for part in ("--pattern", name)]
        gh("release", "download", tag, "--repo", REPO, "--dir", staging, *patterns)
        if {file.name for file in root.iterdir()} != set(names):
            raise ValueError(f"Expected a wheel, source archive and SHA256SUMS for {tag}.")
        for name in names:
            gh(
                "attestation",
                "verify",
                str(root / name),
                "--repo",
                REPO,
                "--source-digest",
                commit,
                "--source-ref",
                "refs/heads/main",
                "--signer-workflow",
                f"{REPO}/.github/workflows/check.yml",
                "--deny-self-hosted-runners",
            )
        # Accept exactly these two files. Never pass extra manifest paths to sha256sum.
        expected = []
        for name in (wheel, source):
            with (root / name).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            expected.append(f"{digest}  {name}")
        if sorted((root / "SHA256SUMS").read_text(encoding="ascii").splitlines()) != sorted(expected):
            raise ValueError(f"Release checksums did not match the two distributions for {tag}.")
        shutil.copytree(root, target)
    print(f"Verified GitHub release {tag} at {commit}. Using the published bytes.")
    return True


def main() -> None:
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = os.environ["EXPECTED_VERSION"]
    reuse = select(project, version, Path("dist"))
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        print(f"reuse={str(reuse).lower()}", file=stream)


if __name__ == "__main__":
    main()
