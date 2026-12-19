"""Bump the VERSION file for a new build: 1.0 -> 1.1 -> ... 1.9 -> 2.0.

build.ps1 calls this on every build and uses the printed version for the zip.
Pass --no-bump to print the current version without changing it.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "VERSION"


def next_version(current: str) -> str:
    major_text, sep, minor_text = current.strip().partition(".")
    if not sep or not major_text.isdigit() or not minor_text.isdigit():
        raise ValueError(f"VERSION must look like 1.0, got {current!r}")
    major, minor = int(major_text), int(minor_text)
    if minor >= 9:
        return f"{major + 1}.0"
    return f"{major}.{minor + 1}"


def main(argv: list[str]) -> int:
    current = VERSION_FILE.read_text(encoding="utf-8").strip()
    if "--no-bump" in argv:
        print(current)
        return 0
    new = next_version(current)
    VERSION_FILE.write_text(new + "\n", encoding="utf-8")
    print(new)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
