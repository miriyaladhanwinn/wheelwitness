"""JSON interface to the same file selection rules used by demo/pypi_trial.py."""

from __future__ import annotations

import json
import unicodedata
from collections import Counter

from packaging.utils import parse_wheel_filename
from pypi_manifest import index_url, parse_release, validate

from wheelwitness.matrix import SIMPLE_TAG
from wheelwitness.reader import _safe_path


def trial_policy(path: str, required_tag: str, selected: str) -> dict:
    """Validate before making a request. These fields stay out of the index URLs and manifest."""
    if path:
        if (len(path) > 240 or path != path.strip() or path.endswith("/") or "${{" in path
                or any(unicodedata.category(c) in {"Cc", "Cf", "Zl", "Zp"} for c in path)):
            raise ValueError("Use one exact relative file path with no expressions, up to 240 characters.")
        try:
            _safe_path(path)
        except ValueError:
            raise ValueError("Use a relative installed file path such as package/py.typed.") from None
    if required_tag:
        if len(required_tag) > 250 or not SIMPLE_TAG.fullmatch(required_tag):
            raise ValueError("Use one exact required tag such as cp312-cp312-win_amd64.")
        if selected and selected != required_tag.lower():
            raise ValueError("Clear the shared tag filter to check a different required tag.")
    return {"required": [path] if path else [], "tags": [required_tag.lower()] if required_tag else []}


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
