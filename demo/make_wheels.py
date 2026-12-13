"""Build tiny demonstrator archives that WheelWitness can inspect offline."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def make_wheel(
    directory: Path, version: str, *, name="demo", tags="py3-none-any",
    python=">=3.10", requirements: tuple[str, ...] = (), extras: tuple[str, ...] = (),
    entries="[console_scripts]\ndemo = demo:main\n", files: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}-{version}-{tags}.whl"
    root = f"{name}-{version}.dist-info"
    from packaging.tags import parse_tag
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        fields = ["Metadata-Version: 2.1", f"Name: {name}", f"Version: {version}"]
        if python:
            fields.append(f"Requires-Python: {python}")
        fields.extend(f"Requires-Dist: {x}" for x in requirements)
        fields.extend(f"Provides-Extra: {x}" for x in extras)
        fields.extend(f"{k}: {v}" for k, v in (headers or {}).items())
        archive.writestr(root + "/METADATA", "\n".join(fields) + "\n\n")
        archive.writestr(root + "/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\n" +
                         "".join(f"Tag: {t}\n" for t in sorted(parse_tag(tags), key=str)))
        archive.writestr(root + "/RECORD", "")
        if entries:
            archive.writestr(root + "/entry_points.txt", entries)
        for f, contents in (files if files is not None else {"demo/__init__.py": "raise RuntimeError('must not import')"}).items():
            archive.writestr(f, contents)
    return path


if __name__ == "__main__":
    import sys
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo-out")
    print(make_wheel(output, "1.0", requirements=("requests>=2",),
                     extras=("cli",), files={"demo/__init__.py": "", "demo/py.typed": ""}))
    print(make_wheel(output, "1.1", python=">=3.11", requirements=("httpx>=0.28",), entries=""))
