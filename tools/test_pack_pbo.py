import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pack_pbo import pack  # noqa: E402


def read_pbo(path: Path) -> dict[str, bytes]:
    raw = path.read_bytes()
    pos = 0
    entries = []
    while True:
        end = raw.index(b"\x00", pos)
        name = raw[pos:end].decode("ascii")
        pos = end + 1
        packing, original, reserved, timestamp, data_size = struct.unpack_from("<5I", raw, pos)
        pos += 20
        if name == "":
            break
        entries.append((name, data_size))
    files = {}
    for name, size in entries:
        files[name] = raw[pos : pos + size]
        pos += size
    assert raw[pos] == 0
    assert raw[pos + 1 : pos + 21] == hashlib.sha1(raw[:pos]).digest()
    return files


def test_pack_round_trip(tmp_path):
    src = tmp_path / "vocal_npc"
    (src / "functions").mkdir(parents=True)
    (src / "config.cpp").write_bytes(b"class CfgPatches {};\n")
    (src / "functions" / "fn_init.sqf").write_bytes(b'hint "hi";\n')
    out = tmp_path / "out" / "vocal_npc.pbo"

    pack(src, out)

    files = read_pbo(out)
    assert files["$PREFIX$"].strip() == b"vocal_npc"
    assert files["config.cpp"] == b"class CfgPatches {};\n"
    assert files["functions\\fn_init.sqf"] == b'hint "hi";\n'
