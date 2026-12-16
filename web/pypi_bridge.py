"""JSON interface to the same file selection rules used by demo/pypi_trial.py."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter

from packaging.utils import parse_wheel_filename
from pypi_manifest import index_url, parse_release, validate

from wheelwitness.matrix import SIMPLE_TAG
from wheelwitness.reader import _safe_path


def _requirements(raw: str, label: str) -> list[str]:
    # Only a line feed separates entries. Reject other separators during
    # validation so the CLI, workflow and copied links all see the same list.
    entries = [line for line in raw.split("\n") if line]
    if len(entries) > 16:
        raise ValueError(f"Use at most 16 required {label} in a public trial.")
    return list(dict.fromkeys(entries))


def trial_policy(paths: str, required_tags: str, selected: str) -> dict:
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
    return {"required": required, "tags": list(dict.fromkeys(tag.lower() for tag in tags))}


def trial_request(raw: str, previous: str = "", candidate: str = "") -> str:
    """Return exact release URLs or parse the two responses. This module has no network access."""
    try:
        inputs = json.loads(raw)
        path, required_tag = inputs.pop("path", ""), inputs.pop("requireTag", "")
        project, old, new, tag = validate(**inputs)
        policy = trial_policy(path, required_tag, tag)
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
