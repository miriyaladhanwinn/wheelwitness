"""CLI and reports for WheelWitness."""
from __future__ import annotations

import argparse
import html
import json
import sys
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path

from . import __version__
from .compare import DEFAULT_PYTHON, apply_waivers, compare, load_waivers, parse_python
from .config import Policy, load_policy
from .matrix import compare_releases, read_release
from .reader import read_wheel

SCHEMA_VERSION = 1


def _visible(value: str) -> str:
    return "".join(c if c.isprintable() else f"\\u{ord(c):04x}" for c in value)


def _emit(text: str, *, error: bool = False) -> None:
    """Keep the gate result intact on redirected Windows and other legacy streams."""
    stream = sys.stderr if error else sys.stdout
    try:
        print(text, file=stream)
    except UnicodeEncodeError:
        encoding = stream.encoding or "ascii"
        safe = text.replace("→", "->").replace("·", "-")
        print(safe.encode(encoding, errors="backslashreplace").decode(encoding), file=stream)


def _markdown(value: str) -> str:
    escaped = html.escape(_visible(value), quote=False)
    return escaped.translate(str.maketrans({c: f"&#{ord(c)};" for c in ("|[]`*_" + chr(92))}))


def _output(report: dict, style: str) -> str:
    if style == "json":
        return json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True)
    if "error" in report:
        escape = _markdown if style == "markdown" else _visible
        return f"WheelWitness: {escape(report['error'])}"
    title = f"{report['distribution']} {report['baseline']} → {report['candidate']}"
    outcome = f"Gate: {report['gate'].upper()} · Targets: {', '.join(report['python_targets'])}"
    context = [outcome]
    if policy := report.get("policy"):
        context.append("Project policy: [tool.wheelwitness] · Strict: " + ("yes" if policy["strict"] else "no"))
        if policy["required_paths"]:
            context.append("Required files: " + ", ".join(policy["required_paths"]))
    if matrix := report.get("matrix"):
        context.append(f"Wheels: {len(matrix['baseline_wheels'])} → {len(matrix['candidate_wheels'])}"
                       f" · Compared pairs: {len(matrix['pairs'])}"
                       f" · Removed tags: {len(matrix['removed_tags'])} · Added tags: {len(matrix['added_tags'])}")
        if matrix["added_tags"]:
            context.append("Added tags: " + ", ".join(matrix["added_tags"]))
        if matrix["required_tags"]:
            context.append("Required tags: " + ", ".join(matrix["required_tags"]))
        if not matrix["pairs"]:
            context.append("No shared tags. Only release coverage and candidate requirements were checked.")
    if style == "markdown":
        lines = [f"## WheelWitness: {_markdown(title)}", "", "\n\n".join(map(_markdown, context)), ""]
        if report["findings"]:
            lines += ["| Result | Rule | Subject | Detail |", "|---|---|---|---|"]
            for f in report["findings"]:
                status = "waived" if f["waiver"] else f["severity"]
                detail = f["detail"] + (f" (waived: {f['waiver']})" if f["waiver"] else "")
                lines.append("| " + " | ".join(map(_markdown, [status, f["rule"], f["subject"], detail])) + " |")
        else:
            lines.append("No monitored release-contract changes.")
        return "\n".join(lines)
    lines = [_visible(title), *map(_visible, context)]
    for f in report["findings"]:
        status = "WAIVED" if f["waiver"] else f["severity"].upper()
        suffix = f" [waived: {f['waiver']}]" if f["waiver"] else ""
        lines.append(_visible(f"{status} {f['rule']} {f['subject']}: {f['detail']}{suffix}"))
    if not report["findings"]:
        lines.append("No monitored release-contract changes.")
    return "\n".join(lines)


def _write_report(destination: Path, content: str) -> bool:
    # Exclusive creation prevents replacing inputs, aliases, or earlier reports.
    try:
        with destination.open("x", encoding="utf-8") as stream:
            stream.write(content + "\n")
    except (OSError, ValueError) as error:
        _emit(f"WheelWitness: cannot write report: {_visible(str(error))}", error=True)
        return False
    _emit(_visible(f"Report written to {destination}"))
    return True


def _quiet(report: dict, *, strict: bool) -> str:
    blockers = [f for f in report["findings"]
                if not f["waiver"] and (strict or f["severity"] == "fail")]
    lines = [_visible(f"{f['severity'].upper()} {f['rule']} {f['subject']}: {f['detail']}")
             for f in blockers]
    lines.append(f"WheelWitness: {report['gate'].upper()} ({len(blockers)} blocking)")
    return "\n".join(lines)


def main(argv: list[str] | None = None, *, policy: Policy | None = None) -> int:
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--version", action="version", version=__version__)
    arg.add_argument("baseline", type=Path, help="previous .whl file or --matrix directory")
    arg.add_argument("candidate", type=Path, help="proposed .whl file or --matrix directory")
    arg.add_argument("--matrix", action="store_true", help="compare two directories of wheels by exact tags")
    arg.add_argument("--config", type=Path, action="append", metavar="FILE",
                     help="read [tool.wheelwitness] from this TOML file and add any command-line requirements")
    arg.add_argument("--require-tag", action="append", default=[],
                     help="require one exact interpreter-abi-platform tag in the candidate matrix; repeatable")
    arg.add_argument("--python", action="append", help="supported target, repeatable; default: 3.8.0 through 3.15.0")
    arg.add_argument("--waivers", type=Path, help="optional exact-match JSON policy")
    arg.add_argument("--as-of", type=date.fromisoformat, help="evaluate waiver expiry on this date; default: current UTC")
    arg.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    arg.add_argument("--strict", action="store_true", help="fail on unauthorised warnings as well as hard breaks")
    arg.add_argument("--show-asset-paths", action="store_true",
                     help="show individual removed asset paths instead of grouping matched filename rotations")
    arg.add_argument("--require-path", action="append", default=[],
                     help="require an exact installed file path in the candidate; repeatable")
    modes = arg.add_mutually_exclusive_group()
    modes.add_argument("--output", type=Path, help="write the full report to a new file")
    modes.add_argument("--quiet", action="store_true", help="show only text summary and blocking findings")
    opts = arg.parse_args(argv)
    if opts.quiet and opts.format != "text":
        arg.error("--quiet requires --format text")
    try:
        if opts.config is not None:
            if policy is not None or len(opts.config) != 1:
                raise ValueError("supply only one project policy")
            policy = load_policy(opts.config[0])
        configured = policy or Policy()
        targets = tuple(dict.fromkeys((*configured.targets, *map(parse_python, opts.python or ())))) or DEFAULT_PYTHON
        paths = tuple(dict.fromkeys((*configured.paths, *opts.require_path)))
        tags = (*configured.tags, *opts.require_tag)
        strict = configured.strict or opts.strict
        matrix = None
        if opts.matrix:
            baseline = read_release(opts.baseline)
            candidate = read_release(opts.candidate)
            findings, matrix = compare_releases(
                baseline, candidate, targets, group_assets=not opts.show_asset_paths,
                required_paths=paths, required_tags=tags,
            )
        else:
            if tags:
                raise ValueError("--require-tag requires --matrix and two wheel directories")
            baseline = read_wheel(opts.baseline)
            candidate = read_wheel(opts.candidate)
            findings = compare(baseline, candidate, targets, group_assets=not opts.show_asset_paths,
                               required_paths=paths)
        if opts.waivers:
            findings = apply_waivers(findings, load_waivers(opts.waivers), opts.as_of or datetime.now(timezone.utc).date())
        fail = any(not item.waiver and (strict or item.severity == "fail") for item in findings)
        report = {
            "schema_version": SCHEMA_VERSION, "distribution": candidate.name,
            "baseline": baseline.version, "candidate": candidate.version, "gate": "fail" if fail else "pass",
            "python_targets": list(targets), "findings": [asdict(item) for item in findings],
        }
        if matrix is not None:
            report["matrix"] = matrix
        if policy is not None:
            report["policy"] = {"required_paths": list(paths), "strict": strict}
        if opts.output is not None:
            if not _write_report(opts.output, _output(report, opts.format)):
                return 2
        elif opts.quiet:
            _emit(_quiet(report, strict=strict))
        else:
            _emit(_output(report, opts.format))
        return int(fail)
    except ValueError as error:
        report = {"schema_version": SCHEMA_VERSION, "gate": "error", "error": str(error)}
        rendered = _output(report, opts.format)
        if opts.output is not None:
            _write_report(opts.output, rendered)
        else:
            _emit(rendered, error=opts.format != "json")
        return 2
