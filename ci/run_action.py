"""Run the CLI and publish its report to the GitHub Actions step summary."""
import json
import sys
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from os import environ
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from wheelwitness.cli import _markdown, _output
from wheelwitness.cli import main as wheelwitness
from wheelwitness.config import load_policy


@contextmanager
def _baseline(local: str, public: str, tag: str, candidate: str):
    """Only an explicit public spec can trigger a request. Never infer it from a local file."""
    if not public:
        yield local, ""
        return
    # The composite action runs this file directly from its own checkout.
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from demo.pypi_manifest import validate_baseline
    from demo.pypi_trial import download_verified, release

    name, separator, version = public.partition("==")
    if not separator or not name or not version or "=" in version or any(c.isspace() for c in public):
        raise ValueError("Use pypi-baseline with a public project and exact version such as packaging==25.0.")
    project, old, tag = validate_baseline(name, version, tag)
    directory = Path(candidate)
    if not directory.is_dir() or not any(directory.glob("*.whl")):
        raise ValueError("A PyPI baseline requires a candidate directory containing .whl files at its root.")
    with TemporaryDirectory(prefix="wheelwitness-") as temporary:
        source = release(project, old, tag)
        folder = Path(temporary) / "previous"
        download_verified(source["files"], folder)
        scope = f"Selected baseline tag {_markdown(tag)}" if tag else "All non-yanked baseline wheels"
        note = (
            f"**PyPI baseline** · [{_markdown(project)} {_markdown(str(old))}]({source['source']}) · "
            f"{len(source['files'])} verified by size and SHA-256. {scope}. "
            f"Skipped {source['skipped']['yanked']} yanked and "
            f"{source['skipped']['other_tags']} outside the tag filter. "
            "All candidate wheels are checked.\n\n"
        )
        yield str(folder), note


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


def _save_report(content: str) -> str:
    """Give later steps a fresh file without accepting an output path from a wheel."""
    directory = environ.get("RUNNER_TEMP", "")
    if not directory or "\n" in directory or "\r" in directory or not Path(directory).is_absolute():
        raise ValueError("Missing or invalid runner temporary directory.")
    with NamedTemporaryFile(mode="w", dir=directory, prefix="wheelwitness-", suffix=".json",
                            encoding="utf-8", newline="\n", delete=False) as report:
        report.write(content)
        return report.name


def main() -> int:
    strict = environ.get("WW_STRICT", "false").lower()
    report_only = environ.get("WW_REPORT_ONLY", "false").lower()
    save = environ.get("WW_SAVE_REPORT", "false").lower()
    report_path = ""
    matrix = environ.get("WW_MATRIX", "false").lower()
    as_of = environ.get("WW_AS_OF", "")
    before, after = environ.get("WW_BASELINE", ""), environ.get("WW_CANDIDATE", "")
    public = environ.get("WW_PYPI_BASELINE", "")
    selected_tag = environ.get("WW_PYPI_TAG", "")
    note = markdown = ""
    output, errors = StringIO(), StringIO()
    if not after or bool(before) == bool(public):
        rc = 2
        errors.write("Choose exactly one of baseline or pypi-baseline, and provide a candidate.")
    elif selected_tag and not public:
        rc = 2
        errors.write("pypi-tag requires pypi-baseline.")
    elif strict not in {"true", "false"} or report_only not in {"true", "false"}:
        rc = 2
        errors.write("strict and report-only must be true or false.")
    elif matrix not in {"true", "false"}:
        rc = 2
        errors.write("matrix must be true or false.")
    elif save not in {"true", "false"}:
        rc = 2
        errors.write("save-report must be true or false.")
    elif as_of and not _valid_replay_date(as_of):
        rc = 2
        errors.write("as-of must be a valid calendar date in YYYY-MM-DD format.")
    else:
        args = ["--format", "json" if save == "true" else "markdown"]
        if matrix == "true" or public:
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
        try:
            # Validate the local policy before an optional public download.
            config = environ.get("WW_CONFIG")
            policy = load_policy(Path(config)) if config else None
            with (
                _baseline(before, public, selected_tag, after) as (path, note),
                redirect_stdout(output), redirect_stderr(errors),
            ):
                rc = wheelwitness([*args, "--", path, after], policy=policy)
            if save == "true":
                # Use the same comparison for the full file and the bounded summary.
                raw = output.getvalue()
                markdown = _output(json.loads(raw), "markdown")
                if rc == 2:
                    errors.write(markdown)
                else:
                    try:
                        report_path = _save_report(raw)
                    except (OSError, ValueError):
                        rc = 2
                        errors.write("Cannot save the JSON report. Check the runner temporary directory.")
            else:
                markdown = output.getvalue()
        except (OSError, ValueError, KeyError, TypeError) as error:
            rc = 2
            errors.write("Cannot prepare release inputs. " + _markdown(str(error))[:600])
    content = note + markdown
    if rc == 2:
        detail = " ".join(errors.getvalue().splitlines())
        content = "### WheelWitness: invalid input\n\n" + detail
    with Path(environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8", newline="\n") as summary:
        if report_only == "true" and rc == 1:
            summary.write("> Report-only mode: these policy findings would block an enforced release.\n\n")
        summary.write(_summary(content).rstrip() + "\n")
    with Path(environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as result:
        result.write(f"exit-code={rc}\n")
        if report_path:
            result.write(f"report-path={report_path}\n")
    print(f"WheelWitness exit code: {rc}. See the step summary.")
    return 0 if report_only == "true" and rc == 1 else rc


if __name__ == "__main__":
    raise SystemExit(main())
