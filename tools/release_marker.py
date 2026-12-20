"""Remember whether the user answered Yes to publishing a GitHub Release.

build.ps1 writes the marker when the user answers Yes. release_on_push.ps1 (the
pre-push hook) publishes only when the marker holds the version being pushed,
and clears it after a successful publish.

CLI (used by the PowerShell scripts):
    python release_marker.py set <version>      write the marker
    python release_marker.py clear              delete the marker
    python release_marker.py check <version>    exit 0 if the marker matches, else 1
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = ROOT / "build" / "publish-release.txt"


def write(version: str, path: Path = MARKER) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(version.strip() + "\n", encoding="utf-8")


def clear(path: Path = MARKER) -> None:
    path.unlink(missing_ok=True)


def requested(version: str, path: Path = MARKER) -> bool:
    if not path.exists():
        return False
    return path.read_text(encoding="utf-8").strip() == version.strip()


def main(argv: list[str]) -> int:
    marker = MARKER
    args = list(argv)
    if "--marker" in args:
        i = args.index("--marker")
        marker = Path(args[i + 1])
        del args[i : i + 2]
    if not args:
        print(__doc__)
        return 2
    command, operands = args[0], args[1:]
    if command == "set" and len(operands) == 1:
        write(operands[0], marker)
        return 0
    if command == "clear" and not operands:
        clear(marker)
        return 0
    if command == "check" and len(operands) == 1:
        return 0 if requested(operands[0], marker) else 1
    print(f"Unknown or incomplete command: {argv}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
