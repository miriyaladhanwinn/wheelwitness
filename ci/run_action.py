"""Run the CLI and publish its report to the GitHub Actions step summary."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from os import environ
from pathlib import Path

from wheelwitness.cli import main as wheelwitness


def _summary(content: str) -> str:
    # GitHub rejects the whole step summary above 1 MiB. Leave room for the notice
    # and a report-only banner. Preserve complete rows and the original gate code.
    limit = 1_000_000
    data = content.encode("utf-8")
    if len(data) <= limit:
        return content
    prefix = data[:limit].rpartition(b"\n")[0].decode("utf-8")
    return prefix + "\n\n> Summary truncated. Rerun the CLI with `--output` for the full report."


def _valid_replay_date(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def main() -> int:
    strict = environ.get("WW_STRICT", "false").lower()
    report_only = environ.get("WW_REPORT_ONLY", "false").lower()
    matrix = environ.get("WW_MATRIX", "false").lower()
    as_of = environ.get("WW_AS_OF", "")
    before, after = environ.get("WW_BASELINE"), environ.get("WW_CANDIDATE")
    output, errors = StringIO(), StringIO()
    if not before or not after:
        rc = 2
        errors.write("Both wheel paths are required.")
    elif strict not in {"true", "false"} or report_only not in {"true", "false"}:
        rc = 2
        errors.write("strict and report-only must be true or false.")
    elif matrix not in {"true", "false"}:
        rc = 2
        errors.write("matrix must be true or false.")
    elif as_of and not _valid_replay_date(as_of):
        rc = 2
        errors.write("as-of must be a valid calendar date in YYYY-MM-DD format.")
    else:
        args = ["--format", "markdown"]
        if matrix == "true":
            args.append("--matrix")
        for tag in environ.get("WW_REQUIRED_TAGS", "").splitlines():
            if tag := tag.strip():
                args.append("--require-tag=" + tag)
        if as_of:
            args.append("--as-of=" + as_of)
        for target in environ.get("WW_PYTHON_TARGETS", "").split():
            args.append("--python=" + target)
        for path in environ.get("WW_REQUIRED_PATHS", "").split("\n"):
            if path := path.strip():
                args.append("--require-path=" + path)
        if waivers := environ.get("WW_WAIVERS"):
            args.append("--waivers=" + waivers)
        if strict == "true":
            args.append("--strict")
        with redirect_stdout(output), redirect_stderr(errors):
            rc = wheelwitness([*args, "--", before, after])
    content = output.getvalue()
    if rc == 2:
        detail = " ".join(errors.getvalue().splitlines())
        content = "### WheelWitness: invalid input\n\n" + detail
    with Path(environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8", newline="\n") as summary:
        if report_only == "true" and rc == 1:
            summary.write("> Report-only mode: these policy findings would block an enforced release.\n\n")
        summary.write(_summary(content).rstrip() + "\n")
    with Path(environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as result:
        result.write(f"exit-code={rc}\n")
    print(f"WheelWitness exit code: {rc}. See the step summary.")
    return 0 if report_only == "true" and rc == 1 else rc


if __name__ == "__main__":
    raise SystemExit(main())
