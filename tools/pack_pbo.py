"""Pack a folder into an Arma 3 PBO (uncompressed, no binarisation).

Usage: python pack_pbo.py <source_folder> <output.pbo>

Writes a $PREFIX$ entry from the folder name, so paths inside the addon resolve
the same way they do in a normal addon build.
"""

from __future__ import annotations

import hashlib
import struct
import sys
import time
from pathlib import Path

PACKING_UNCOMPRESSED = 0x00000000


def _header(name: str, packing: int, original: int, timestamp: int, data_size: int) -> bytes:
    return name.encode("ascii") + b"\x00" + struct.pack(
        "<5I", packing, original, 0, timestamp, data_size
    )


def collect_files(src: Path) -> list[tuple[str, bytes]]:
    files: list[tuple[str, bytes]] = []
    for path in sorted(src.rglob("*")):
        if path.is_file():
            rel = path.relative_to(src).as_posix().replace("/", "\\")
            files.append((rel, path.read_bytes()))
    return files


def pack(src: Path, dst: Path) -> None:
    if not src.is_dir():
        raise SystemExit(f"source folder not found: {src}")

    files = collect_files(src)
    prefix = src.name.encode("ascii")  # folder name becomes the addon prefix
    files.insert(0, ("$PREFIX$", prefix + b"\r\n"))
    timestamp = int(time.time())

    out = bytearray()
    for name, data in files:
        out += _header(name, PACKING_UNCOMPRESSED, len(data), timestamp, len(data))
    out += b"\x00" * 21  # empty filename terminates the header block

    for _name, data in files:
        out += data

    digest = hashlib.sha1(bytes(out)).digest()
    out += b"\x00" + digest

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(bytes(out))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    pack(Path(argv[0]), Path(argv[1]))
    print(f"packed {argv[0]} -> {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
