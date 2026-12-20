import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from release_marker import clear, main, requested, write  # noqa: E402


@pytest.fixture
def marker(tmp_path):
    return tmp_path / "build" / "publish-release.txt"


def test_nothing_requested_when_marker_missing(marker):
    assert requested("1.3", marker) is False


def test_write_then_requested_for_same_version(marker):
    write("1.3", marker)
    assert requested("1.3", marker) is True


def test_marker_for_other_version_does_not_match(marker):
    write("1.3", marker)
    assert requested("1.4", marker) is False


def test_write_creates_parent_folder(marker):
    assert not marker.parent.exists()
    write("1.3", marker)
    assert marker.read_text(encoding="utf-8").strip() == "1.3"


def test_clear_removes_marker(marker):
    write("1.3", marker)
    clear(marker)
    assert not marker.exists()
    assert requested("1.3", marker) is False


def test_clear_is_safe_when_missing(marker):
    clear(marker)
    assert not marker.exists()


def test_whitespace_around_marker_content_is_ignored(marker):
    marker.parent.mkdir(parents=True)
    marker.write_text("  1.3\r\n", encoding="utf-8")
    assert requested("1.3", marker) is True


def test_cli_check_exit_codes(marker):
    write("1.3", marker)
    assert main(["check", "1.3", "--marker", str(marker)]) == 0
    assert main(["check", "1.4", "--marker", str(marker)]) == 1


def test_cli_set_and_clear(marker):
    assert main(["set", "2.0", "--marker", str(marker)]) == 0
    assert requested("2.0", marker) is True
    assert main(["clear", "--marker", str(marker)]) == 0
    assert not marker.exists()
