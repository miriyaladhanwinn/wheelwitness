"""JSON interface to the same file selection rules used by demo/pypi_trial.py."""

from __future__ import annotations

import json
from collections import Counter

from packaging.utils import parse_wheel_filename
from pypi_manifest import index_url, parse_release, validate


def trial_request(raw: str, previous: str = "", candidate: str = "") -> str:
    """Return exact release URLs or parse the two responses. This module has no network access."""
    try:
        project, old, new, tag = validate(**json.loads(raw))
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
            "removed": sorted(before.keys() - after.keys()),
            "added": sorted(after.keys() - before.keys()),
            "shared": len(before.keys() & after.keys()),
            "ambiguous": any(count > 1 for counts in (before, after) for count in counts.values()),
        })
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        return json.dumps({"error": "Unexpected PyPI metadata. Check the releases on PyPI."})
    except ValueError as error:
        return json.dumps({"error": str(error)[:400]})
