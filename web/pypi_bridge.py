"""JSON interface to the same file selection rules used by demo/pypi_trial.py."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter

from packaging.utils import (
    InvalidWheelFilename,
    canonicalize_name,
    parse_wheel_filename,
)
from pypi_manifest import index_url, parse_release, validate, validate_project

from wheelwitness.compare import parse_python
from wheelwitness.matrix import SIMPLE_TAG
from wheelwitness.reader import _safe_path


def _requirements(raw: str, label: str) -> list[str]:
    # Only a line feed separates entries. Reject other separators during
    # validation so the CLI, workflow and copied links all see the same list.
    entries = [line for line in raw.split("\n") if line]
    if len(entries) > 16:
        raise ValueError(f"Use at most 16 required {label} in a public trial.")
    return list(dict.fromkeys(entries))


def trial_policy(paths: str, required_tags: str, selected: str, python: str) -> dict:
    """Validate before making a request. These fields stay out of the index URLs and manifest."""
    required = _requirements(paths, "files")
    tags = _requirements(required_tags, "tags")
    for path in required:
        if (len(path) > 240 or path != path.strip() or path.endswith("/") or "${{" in path
                or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} or c == "\ufffd" for c in path)):
            raise ValueError("Use one relative file path per line, up to 240 characters, without expressions.")
        try:
            _safe_path(path)
        except ValueError:
            raise ValueError("Use a relative installed file path such as package/py.typed.") from None
    for required_tag in tags:
        if len(required_tag) > 250 or not SIMPLE_TAG.fullmatch(required_tag):
            raise ValueError("Use one exact tag per line, such as cp312-cp312-win_amd64.")
        if selected and selected != required_tag.lower():
            raise ValueError("Clear the shared tag filter to check a different required tag.")
    targets = list(dict.fromkeys(parse_python(value) for value in python.split()))
    if len(targets) > 16 or len(" ".join(targets)) > 256:
        raise ValueError("Use at most 16 Python targets and 256 characters in a public trial.")
    return {"required": required, "tags": list(dict.fromkeys(tag.lower() for tag in tags)),
            "targets": targets}


def trial_versions(raw: str, response: str | None = None) -> str:
    """Resolve a public project to an exact pair without trusting any index URLs."""
    try:
        fields = json.loads(raw)
        project, tag = validate_project(fields["project"], fields.get("tag", ""))
        trial_policy(fields.get("path", ""), fields.get("requireTag", ""), tag, fields.get("python", ""))
        if response is None:
            return json.dumps({"url": f"https://pypi.org/simple/{project}/"})

        index = json.loads(response)
        if canonicalize_name(index["name"], validate=True) != project:
            raise ValueError("PyPI returned a different project.")
        if not isinstance(index["files"], list):
            raise TypeError("Invalid file list")
        versions = set()
        for file in index["files"]:
            name = file["filename"]
            if not name.endswith(".whl") or file.get("yanked", False) is not False:
                continue
            if len(name) > 255:
                continue
            try:
                dist, version, _, _ = parse_wheel_filename(name)
            except InvalidWheelFilename:
                # Old indexes can contain filenames that predate current rules.
                continue
            if dist != project:
                raise ValueError("Unexpected project in the PyPI wheel list.")
            if not version.is_prerelease and version.local is None:
                versions.add(version)
        if len(versions) < 2:
            raise ValueError("Found fewer than two stable releases with wheels. Enter exact versions instead.")
        # Do not restrict discovery to a platform. A removed build must stay visible.
        old, new = sorted(versions)[-2:]
        return json.dumps({"before": str(old), "after": str(new)})
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        return json.dumps({"error": "Could not read the PyPI project index. Enter exact versions instead."})
    except ValueError as error:
        return json.dumps({"error": str(error)[:400]})


def trial_request(raw: str, previous: str = "", candidate: str = "") -> str:
    """Return exact release URLs or parse the two responses. This module has no network access."""
    try:
        inputs = json.loads(raw)
        path, required_tag = inputs.pop("path", ""), inputs.pop("requireTag", "")
        python = inputs.pop("python", "")
        project, old, new, tag = validate(**inputs)
        policy = trial_policy(path, required_tag, tag, python)
        if not previous and not candidate:
            return json.dumps({"urls": [index_url(project, version) for version in (old, new)]})
        manifest = {
            "project": project,
            "tag": tag or None,
            "previous": parse_release(json.loads(previous), project, old, tag),
            "candidate": parse_release(json.loads(candidate), project, new, tag),
        }

        def tags(side: str) -> Counter:
            return Counter(
                str(value)
                for file in manifest[side]["files"]
                for value in parse_wheel_filename(file["filename"])[3]
            )

        before, after = tags("previous"), tags("candidate")
        return json.dumps({
            "manifest": manifest,
            "policy": policy,
            "removed": sorted(before.keys() - after.keys()),
            "added": sorted(after.keys() - before.keys()),
            "shared": len(before.keys() & after.keys()),
            "ambiguous": any(count > 1 for counts in (before, after) for count in counts.values()),
        })
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        return json.dumps({"error": "Unexpected PyPI metadata. Check the releases on PyPI."})
    except ValueError as error:
        return json.dumps({"error": str(error)[:400]})
